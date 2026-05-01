import pytest

from odoo_mcp.tenant import (
    MissingHeaderError,
    derive_db_name,
    from_headers,
    normalize_hostname,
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


def test_normalize_hostname_strips_url():
    assert normalize_hostname("https://Bombo.Hexhosted.com:8443/odoo") == "bombo.hexhosted.com"


def test_normalize_hostname_plain():
    assert normalize_hostname("  Tenant.Example.COM  ") == "tenant.example.com"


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
    assert t.hostname == "bombo.hexhosted.com"
    assert t.db_name == "custom-db"
    assert t.user == "ops@example.com"
    assert t.password == "s3cret"
    assert t.allow_writes is True
    assert t.session_key == "bombo.hexhosted.com|custom-db|ops@example.com"
    assert t.log_tag == "ops@example.com@bombo.hexhosted.com"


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
