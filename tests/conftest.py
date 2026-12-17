import pytest


@pytest.fixture(autouse=True)
def _no_host_allowlist(monkeypatch):
    monkeypatch.delenv("ODOO_ALLOWED_HOSTS", raising=False)
