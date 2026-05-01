from dataclasses import dataclass
from urllib.parse import urlparse


class MissingHeaderError(PermissionError):
    pass


@dataclass(frozen=True)
class Tenant:
    hostname: str
    db_name: str
    user: str
    password: str
    allow_writes: bool

    @property
    def log_tag(self) -> str:
        return f"{self.user}@{self.hostname}"

    @property
    def session_key(self) -> str:
        return f"{self.hostname}|{self.db_name}|{self.user}"


def normalize_hostname(raw: str) -> str:
    host = raw.strip().lower()
    if "://" in host:
        host = urlparse(host).hostname or host
    return host.split(":")[0]


def derive_db_name(hostname: str) -> str:
    label = hostname.split(".", 1)[0]
    if not label:
        raise ValueError(f"Cannot derive db name from hostname '{hostname}'")
    return f"{label}-db"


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

    hostname = normalize_hostname(hostname_raw)
    if not db_name:
        db_name = derive_db_name(hostname)

    return Tenant(
        hostname=hostname,
        db_name=db_name,
        user=user,
        password=password,
        allow_writes=allow_writes,
    )
