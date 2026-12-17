import logging

import pytest
from starlette.datastructures import Headers as StarletteHeaders

from odoo_mcp.tenant import (
    DuplicateHeaderError,
    HostNotAllowedError,
    MissingHeaderError,
    check_host_allowed,
    derive_db_name,
    describe_allowlist,
    from_headers,
    normalize_base_url,
    parse_bool,
)


class Headers(dict):
    """Case-insensitive on .get(), like a real request headers dict."""

    def get(self, key, default=None):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default


def test_derive_db_name_simple():
    assert derive_db_name("bombo.hexhosted.com") == "bombo-db"


def test_derive_db_name_single_label():
    assert derive_db_name("hexcladsecurity") == "hexcladsecurity-db"


def test_derive_db_name_empty():
    with pytest.raises(ValueError):
        derive_db_name("")


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("  Tenant.Example.COM  ", "https://tenant.example.com"),
        ("https://Bombo.Hexhosted.com:8443/odoo", "https://bombo.hexhosted.com:8443"),
        ("http://odoo-web:8069", "http://odoo-web:8069"),
        ("HTTP://Odoo-Web:8069/", "http://odoo-web:8069"),
        ("odoo-web:8069", "https://odoo-web:8069"),
        ("https://tenant.example.com:443", "https://tenant.example.com"),
        ("http://tenant.example.com:80", "http://tenant.example.com"),
        ("http://tenant.example.com", "http://tenant.example.com"),
    ],
)
def test_normalize_base_url(raw, expected):
    assert normalize_base_url(raw) == expected


def test_normalize_base_url_rejects_bad_scheme():
    with pytest.raises(ValueError, match="scheme"):
        normalize_base_url("ftp://tenant.example.com")


def test_normalize_base_url_rejects_empty_host():
    with pytest.raises(ValueError):
        normalize_base_url("https://")


@pytest.mark.parametrize(
    "raw,expected",
    [("true", True), ("True", True), ("TRUE", True), ("false", False), ("", False), (None, False)],
)
def test_parse_bool(raw, expected):
    assert parse_bool(raw) is expected


def test_from_headers_full():
    h = Headers(
        {
            "X-Odoo-Hostname": "bombo.hexhosted.com",
            "X-Odoo-Db-Name": "custom-db",
            "X-Odoo-User": "ops@example.com",
            "X-Odoo-Password": "s3cret",
            "X-Odoo-Allow-Writes": "true",
        }
    )
    t = from_headers(h)
    assert t.base_url == "https://bombo.hexhosted.com"
    assert t.hostname == "bombo.hexhosted.com"
    assert t.db_name == "custom-db"
    assert t.user == "ops@example.com"
    assert t.password == "s3cret"
    assert t.allow_writes is True
    assert t.session_key == "https://bombo.hexhosted.com|custom-db|ops@example.com"
    assert t.log_tag == "ops@example.com@bombo.hexhosted.com"


def test_from_headers_respects_scheme_and_port():
    h = Headers(
        {
            "X-Odoo-Hostname": "http://odoo-web:8069",
            "X-Odoo-User": "u@x",
            "X-Odoo-Password": "pw",
        }
    )
    t = from_headers(h)
    assert t.base_url == "http://odoo-web:8069"
    assert t.hostname == "odoo-web"
    assert t.db_name == "odoo-web-db"


def test_from_headers_derives_db_when_missing():
    h = Headers(
        {
            "X-Odoo-Hostname": "tenant.example.com",
            "X-Odoo-User": "u@x",
            "X-Odoo-Password": "pw",
        }
    )
    t = from_headers(h)
    assert t.db_name == "tenant-db"
    assert t.allow_writes is False


def test_from_headers_lowercase_keys():
    h = Headers(
        {
            "x-odoo-hostname": "tenant.example.com",
            "x-odoo-user": "u@x",
            "x-odoo-password": "pw",
        }
    )
    t = from_headers(h)
    assert t.hostname == "tenant.example.com"


def test_from_headers_tolerates_url_in_hostname():
    h = Headers(
        {
            "X-Odoo-Hostname": "https://tenant.example.com:8443/",
            "X-Odoo-User": "u@x",
            "X-Odoo-Password": "pw",
        }
    )
    t = from_headers(h)
    assert t.base_url == "https://tenant.example.com:8443"
    assert t.hostname == "tenant.example.com"
    assert t.db_name == "tenant-db"


@pytest.mark.parametrize(
    "drop",
    ["X-Odoo-Hostname", "X-Odoo-User", "X-Odoo-Password"],
)
def test_from_headers_missing_required(drop):
    h = Headers(
        {
            "X-Odoo-Hostname": "tenant.example.com",
            "X-Odoo-User": "u@x",
            "X-Odoo-Password": "pw",
        }
    )
    h.pop(drop)
    with pytest.raises(MissingHeaderError, match=drop):
        from_headers(h)


# --- ODOO_ALLOWED_HOSTS -------------------------------------------------------

_BASE = {"X-Odoo-User": "u", "X-Odoo-Password": "p"}


@pytest.mark.parametrize("value", [None, "", "   "])
def test_allowlist_unset_or_blank_allows_any_host(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("ODOO_ALLOWED_HOSTS", raising=False)
    else:
        monkeypatch.setenv("ODOO_ALLOWED_HOSTS", value)
    t = from_headers(Headers({**_BASE, "X-Odoo-Hostname": "evil.example.com"}))
    assert t.hostname == "evil.example.com"


@pytest.mark.parametrize("value", [",", " , ", ",,,"])
def test_allowlist_set_but_empty_fails_closed(monkeypatch, value):
    monkeypatch.setenv("ODOO_ALLOWED_HOSTS", value)
    with pytest.raises(HostNotAllowedError):
        from_headers(Headers({**_BASE, "X-Odoo-Hostname": "http://odoo-web:8069"}))


def test_allowlist_explicit_port_zero_is_not_the_default_port():
    with pytest.raises(HostNotAllowedError):
        check_host_allowed("http://odoo-web:0", ["odoo-web:80"])


def test_allowlist_accepts_listed_host(monkeypatch):
    monkeypatch.setenv("ODOO_ALLOWED_HOSTS", "odoo-web:8069, other")
    t = from_headers(Headers({**_BASE, "X-Odoo-Hostname": "http://odoo-web:8069"}))
    assert t.base_url == "http://odoo-web:8069"


def test_allowlist_rejects_unlisted_host(monkeypatch):
    monkeypatch.setenv("ODOO_ALLOWED_HOSTS", "odoo-web:8069")
    with pytest.raises(HostNotAllowedError):
        from_headers(Headers({**_BASE, "X-Odoo-Hostname": "https://attacker.example.com"}))


def test_allowlist_rejects_wrong_port(monkeypatch):
    monkeypatch.setenv("ODOO_ALLOWED_HOSTS", "odoo-web:8069")
    with pytest.raises(HostNotAllowedError):
        from_headers(Headers({**_BASE, "X-Odoo-Hostname": "http://odoo-web:9999"}))


def test_allowlist_host_without_port_matches_any_port():
    check_host_allowed("http://odoo-web:8069", ["odoo-web"])
    check_host_allowed("https://odoo-web", ["odoo-web"])


def test_allowlist_default_port_entry():
    check_host_allowed("https://tenant.example.com", ["tenant.example.com:443"])
    with pytest.raises(HostNotAllowedError):
        check_host_allowed("http://tenant.example.com", ["tenant.example.com:443"])


def test_allowlist_is_not_a_suffix_match():
    with pytest.raises(HostNotAllowedError):
        check_host_allowed("http://odoo-web.attacker.com", ["odoo-web"])


# --- repeated X-Odoo-* headers --------------------------------------------------

_FULL = [
    ("x-odoo-hostname", "http://odoo-web:8069"),
    ("x-odoo-db-name", "a-db"),
    ("x-odoo-user", "u"),
    ("x-odoo-password", "pw"),
    ("x-odoo-allow-writes", "false"),
]


def _raw(pairs):
    return StarletteHeaders(raw=[(k.encode(), v.encode()) for k, v in pairs])


def test_single_copy_of_each_header_is_accepted():
    t = from_headers(_raw(_FULL))
    assert t.base_url == "http://odoo-web:8069" and t.allow_writes is False


@pytest.mark.parametrize("name", [k for k, _ in _FULL])
def test_repeated_header_in_mixed_case_is_refused(name):
    pairs = [*_FULL, (name.upper(), "other")]
    with pytest.raises(DuplicateHeaderError):
        from_headers(_raw(pairs))


@pytest.mark.parametrize("first,second", [("false", "true"), ("true", "false")])
def test_repeated_allow_writes_refused_in_either_order(first, second):
    pairs = [p for p in _FULL if p[0] != "x-odoo-allow-writes"]
    pairs += [("x-odoo-allow-writes", first), ("X-Odoo-Allow-Writes", second)]
    with pytest.raises(DuplicateHeaderError):
        from_headers(_raw(pairs))


# --- logging --------------------------------------------------------------------


def test_refused_host_is_logged_without_password(monkeypatch, caplog):
    monkeypatch.setenv("ODOO_ALLOWED_HOSTS", "odoo-web:8069")
    pairs = [("x-odoo-hostname", "https://evil.example.com"), ("x-odoo-user", "u"),
             ("x-odoo-password", "s3cret-pw")]
    with caplog.at_level(logging.WARNING, logger="odoo_mcp.tenant"), pytest.raises(
        HostNotAllowedError
    ):
        from_headers(_raw(pairs))
    messages = [r.getMessage() for r in caplog.records]
    assert messages == ["refused: Odoo host evil.example.com:443 is not in ODOO_ALLOWED_HOSTS"]
    assert "s3cret-pw" not in caplog.text


@pytest.mark.parametrize(
    "value,level,needle",
    [
        (None, logging.WARNING, "any Odoo host"),
        ("odoo-web:8069", logging.INFO, "odoo-web:8069"),
        (",", logging.ERROR, "every request will be refused"),
        ('"odoo-web:8069"', logging.ERROR, "will never match"),
        ("http://odoo-web:8069", logging.ERROR, "will never match"),
        ("odoo-web:abc", logging.ERROR, "will never match"),
    ],
)
def test_describe_allowlist(monkeypatch, value, level, needle):
    if value is not None:
        monkeypatch.setenv("ODOO_ALLOWED_HOSTS", value)
    got_level, message = describe_allowlist()
    assert got_level == level and needle in message


def test_repeated_unknown_x_odoo_header_is_refused():
    with pytest.raises(DuplicateHeaderError):
        from_headers(_raw([*_FULL, ("x-odoo-extra", "a"), ("X-Odoo-Extra", "b")]))
