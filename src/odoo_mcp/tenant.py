import os
from dataclasses import dataclass
from urllib.parse import urlsplit

_DEFAULT_PORTS = {"http": 80, "https": 443}


class MissingHeaderError(PermissionError):
    pass


class HostNotAllowedError(PermissionError):
    pass


@dataclass(frozen=True)
class Tenant:
    base_url: str
    db_name: str
    user: str
    password: str
    allow_writes: bool

    @property
    def hostname(self) -> str:
        return urlsplit(self.base_url).hostname or ""

    @property
    def log_tag(self) -> str:
        return f"{self.user}@{self.hostname}"

    @property
    def session_key(self) -> str:
        return f"{self.base_url}|{self.db_name}|{self.user}"


def normalize_base_url(raw: str) -> str:
    value = raw.strip()
    if "://" not in value:
        value = f"https://{value}"
    parts = urlsplit(value)
    scheme = parts.scheme.lower()
    if scheme not in _DEFAULT_PORTS:
        raise ValueError(f"Unsupported scheme '{parts.scheme}' in X-Odoo-Hostname '{raw}'")
    host = (parts.hostname or "").lower()
    if not host:
        raise ValueError(f"Cannot parse hostname from X-Odoo-Hostname '{raw}'")
    port = parts.port
    if port is None or port == _DEFAULT_PORTS[scheme]:
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def derive_db_name(hostname: str) -> str:
    label = hostname.split(".", 1)[0]
    if not label:
        raise ValueError(f"Cannot derive db name from hostname '{hostname}'")
    return f"{label}-db"


def allowed_hosts() -> list[str]:
    """``ODOO_ALLOWED_HOSTS``: comma-separated ``host`` or ``host:port`` entries.

    Unset or empty allows any host (backward compatible). Set it in production so a
    caller that can inject headers cannot point the server, and the gateway's stored
    Odoo password, at a host of its choosing.
    """
    raw = os.environ.get("ODOO_ALLOWED_HOSTS", "")
    entries = [e.strip().lower() for e in raw.split(",") if e.strip()]
    if raw.strip() and not entries:
        raise HostNotAllowedError("ODOO_ALLOWED_HOSTS is set but lists no hosts")
    return entries


def check_host_allowed(base_url: str, allowed: list[str]) -> None:
    if not allowed:
        return
    parts = urlsplit(base_url)
    host = (parts.hostname or "").lower()
    port = parts.port if parts.port is not None else _DEFAULT_PORTS[parts.scheme]
    for entry in allowed:
        if ":" in entry:
            e_host, _, e_port = entry.rpartition(":")
            if e_host == host and e_port == str(port):
                return
        elif entry == host:
            return
    raise HostNotAllowedError(f"Odoo host '{host}:{port}' is not in ODOO_ALLOWED_HOSTS")


def parse_bool(raw: str | None) -> bool:
    return (raw or "").strip().lower() == "true"


def from_headers(headers) -> Tenant:
    def get(name: str) -> str | None:
        v = headers.get(name)
        if v is None:
            v = headers.get(name.lower())
        return v

    hostname_raw = (get("X-Odoo-Hostname") or "").strip()
    user = (get("X-Odoo-User") or "").strip()
    password = get("X-Odoo-Password") or ""
    db_name = (get("X-Odoo-Db-Name") or "").strip()
    allow_writes = parse_bool(get("X-Odoo-Allow-Writes"))

    missing = [
        name
        for name, val in (
            ("X-Odoo-Hostname", hostname_raw),
            ("X-Odoo-User", user),
            ("X-Odoo-Password", password),
        )
        if not val
    ]
    if missing:
        raise MissingHeaderError(f"Missing required headers: {', '.join(missing)}")

    base_url = normalize_base_url(hostname_raw)
    check_host_allowed(base_url, allowed_hosts())
    if not db_name:
        db_name = derive_db_name(urlsplit(base_url).hostname or "")

    return Tenant(
        base_url=base_url,
        db_name=db_name,
        user=user,
        password=password,
        allow_writes=allow_writes,
    )
