import threading
import time
from dataclasses import dataclass

import requests

from ..tenant import Tenant
from .errors import OdooAuthError, OdooError


@dataclass
class _Entry:
    session: requests.Session
    uid: int
    expires_at: float


class SessionPool:
    def __init__(self, ttl_seconds: int, http_timeout: int, clock=time.time):
        self._ttl = ttl_seconds
        self._timeout = http_timeout
        self._clock = clock
        self._entries: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    def _jsonrpc(self, session: requests.Session, url: str, params: dict):
        payload = {"jsonrpc": "2.0", "method": "call", "params": params, "id": 1}
        r = session.post(url, json=payload, timeout=self._timeout, allow_redirects=False)
        if 300 <= r.status_code < 400:
            raise OdooError(f"Odoo answered {r.status_code} (3xx); not following it")
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            from .errors import from_fault

            raise from_fault(data["error"])
        return data.get("result")

    def get(self, tenant: Tenant) -> tuple[requests.Session, int]:
        now = self._clock()
        with self._lock:
            entry = self._entries.get(tenant.session_key)
            if entry and entry.expires_at > now:
                return entry.session, entry.uid

        session = requests.Session()
        url = f"{tenant.base_url}/jsonrpc"
        uid = self._jsonrpc(
            session,
            url,
            {
                "service": "common",
                "method": "authenticate",
                "args": [tenant.db_name, tenant.user, tenant.password, {}],
            },
        )
        if not uid:
            raise OdooAuthError(
                f"Auth failed for {tenant.hostname} db={tenant.db_name} user={tenant.user}"
            )

        with self._lock:
            self._entries[tenant.session_key] = _Entry(
                session=session, uid=uid, expires_at=self._clock() + self._ttl
            )
        return session, uid

    def invalidate(self, tenant: Tenant) -> None:
        with self._lock:
            self._entries.pop(tenant.session_key, None)
