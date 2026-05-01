from types import SimpleNamespace

import pytest

from odoo_mcp.tenant import MissingHeaderError
from odoo_mcp.tools.write import WritesNotAllowedError, _resolve


class Headers(dict):
    def get(self, key, default=None):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default


def make_ctx(headers: Headers) -> SimpleNamespace:
    return SimpleNamespace(
        request_context=SimpleNamespace(request=SimpleNamespace(headers=headers))
    )


def base_headers(allow_writes: str | None = None) -> Headers:
    h = Headers(
        {
            "X-Odoo-Hostname": "tenant.example.com",
            "X-Odoo-User": "u@x",
            "X-Odoo-Password": "pw",
        }
    )
    if allow_writes is not None:
        h["X-Odoo-Allow-Writes"] = allow_writes
    return h


def test_resolve_returns_tenant_when_allowed():
    tenant = _resolve(make_ctx(base_headers("true")))
    assert tenant.allow_writes is True
    assert tenant.user == "u@x"


def test_resolve_blocks_when_header_missing():
    with pytest.raises(WritesNotAllowedError, match="X-Odoo-Allow-Writes"):
        _resolve(make_ctx(base_headers()))


def test_resolve_blocks_when_header_false():
    with pytest.raises(WritesNotAllowedError):
        _resolve(make_ctx(base_headers("false")))


def test_resolve_blocks_on_garbage_value():
    with pytest.raises(WritesNotAllowedError):
        _resolve(make_ctx(base_headers("yes")))


def test_resolve_propagates_missing_required_header():
    h = base_headers("true")
    h.pop("X-Odoo-Password")
    with pytest.raises(MissingHeaderError):
        _resolve(make_ctx(h))
