from unittest.mock import MagicMock, patch

import pytest

from odoo_mcp.odoo.errors import OdooAuthError, OdooError
from odoo_mcp.odoo.session import SessionPool
from odoo_mcp.tenant import Tenant


def make_tenant(user: str = "u@x", host: str = "tenant.example.com") -> Tenant:
    return Tenant(
        base_url=f"https://{host}",
        db_name=f"{host.split('.', 1)[0]}-db",
        user=user,
        password="pw",
        allow_writes=False,
    )


def _auth_response(uid):
    resp = MagicMock()
    resp.json.return_value = {"result": uid}
    resp.raise_for_status.return_value = None
    resp.status_code = 200
    return resp


def test_get_caches_session():
    clock = [1000.0]
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: clock[0])
    t = make_tenant()

    with patch("requests.Session.post", return_value=_auth_response(7)) as post:
        s1, uid1 = pool.get(t)
        s2, uid2 = pool.get(t)

    assert uid1 == 7 and uid2 == 7
    assert s1 is s2
    assert post.call_count == 1


def test_get_reauths_after_ttl():
    clock = [1000.0]
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: clock[0])
    t = make_tenant()

    with patch("requests.Session.post", side_effect=[_auth_response(1), _auth_response(2)]) as post:
        _, uid1 = pool.get(t)
        clock[0] += 120
        _, uid2 = pool.get(t)

    assert uid1 == 1
    assert uid2 == 2
    assert post.call_count == 2


def test_different_tenants_have_separate_entries():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    a = make_tenant(user="a@x")
    b = make_tenant(user="b@x")

    with patch("requests.Session.post", side_effect=[_auth_response(11), _auth_response(22)]):
        _, uid_a = pool.get(a)
        _, uid_b = pool.get(b)

    assert uid_a == 11
    assert uid_b == 22


def test_auth_fail_raises():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    t = make_tenant()
    with (
        patch("requests.Session.post", return_value=_auth_response(False)),
        pytest.raises(OdooAuthError),
    ):
        pool.get(t)


def test_invalidate_drops_entry():
    pool = SessionPool(ttl_seconds=60, http_timeout=10, clock=lambda: 1000.0)
    t = make_tenant()
    with patch("requests.Session.post", side_effect=[_auth_response(1), _auth_response(2)]) as post:
        pool.get(t)
        pool.invalidate(t)
        _, uid = pool.get(t)
    assert uid == 2
    assert post.call_count == 2


@pytest.mark.parametrize("status", [300, 304, 308])
def test_authenticate_does_not_follow_redirects(status):
    pool = SessionPool(ttl_seconds=60, http_timeout=10)
    redirect = MagicMock(status_code=status)
    with patch("requests.Session.post", return_value=redirect) as post, pytest.raises(OdooError):
        pool.get(make_tenant())
    assert post.call_args.kwargs["allow_redirects"] is False
