from unittest.mock import MagicMock, patch

import pytest

from odoo_mcp.odoo.client import OdooClient
from odoo_mcp.odoo.errors import OdooAuthError, OdooError, OdooValidationError
from odoo_mcp.odoo.session import SessionPool
from odoo_mcp.tenant import Tenant


def make_tenant(base_url: str = "https://tenant.example.com") -> Tenant:
    return Tenant(
        base_url=base_url,
        db_name="tenant-db",
        user="u@x",
        password="pw",
        allow_writes=False,
    )


def _resp(payload):
    r = MagicMock()
    r.json.return_value = payload
    r.raise_for_status.return_value = None
    return r


def test_execute_kw_success():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    client = OdooClient(pool)
    t = make_tenant()

    with patch(
        "requests.Session.post",
        side_effect=[_resp({"result": 7}), _resp({"result": [{"id": 1, "name": "Alice"}]})],
    ):
        result = client.execute_kw(t, "res.users", "read", [[1]], {"fields": ["name"]})

    assert result == [{"id": 1, "name": "Alice"}]


def test_execute_kw_posts_to_tenant_scheme_and_port():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    client = OdooClient(pool)
    t = make_tenant(base_url="http://odoo-web:8069")

    with patch(
        "requests.Session.post",
        side_effect=[_resp({"result": 7}), _resp({"result": []})],
    ) as post:
        client.execute_kw(t, "res.users", "search_read", [[]])

    urls = [call.args[0] for call in post.call_args_list]
    assert urls == ["http://odoo-web:8069/jsonrpc", "http://odoo-web:8069/jsonrpc"]


def test_execute_kw_validation_error():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    client = OdooClient(pool)
    t = make_tenant()

    fault = {"data": {"name": "odoo.exceptions.ValidationError", "message": "bad domain"}}
    with patch(
        "requests.Session.post",
        side_effect=[_resp({"result": 7}), _resp({"error": fault})],
    ), pytest.raises(OdooValidationError, match="bad domain"):
        client.execute_kw(t, "res.users", "search", [[("nope", "=", 1)]])


def test_execute_kw_auth_error_during_session():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    client = OdooClient(pool)
    t = make_tenant()

    fault = {"data": {"name": "odoo.exceptions.AccessDenied", "message": "denied"}}
    with (
        patch("requests.Session.post", side_effect=[_resp({"error": fault})]),
        pytest.raises(OdooAuthError),
    ):
        client.execute_kw(t, "res.users", "search", [[]])


def test_execute_kw_unknown_fault_falls_back_to_base():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    client = OdooClient(pool)
    t = make_tenant()

    fault = {"data": {"name": "weird", "message": "?"}}
    with patch(
        "requests.Session.post",
        side_effect=[_resp({"result": 7}), _resp({"error": fault})],
    ), pytest.raises(OdooError):
        client.execute_kw(t, "res.users", "search", [[]])
