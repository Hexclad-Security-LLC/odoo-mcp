from ..tenant import Tenant
from .errors import from_fault
from .session import SessionPool


class OdooClient:
    def __init__(self, pool: SessionPool):
        self._pool = pool

    def execute_kw(
        self,
        tenant: Tenant,
        model: str,
        method: str,
        args: list,
        kwargs: dict | None = None,
    ):
        session, uid = self._pool.get(tenant)
        url = f"https://{tenant.hostname}/jsonrpc"
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "service": "object",
                "method": "execute_kw",
                "args": [
                    tenant.db_name,
                    uid,
                    tenant.password,
                    model,
                    method,
                    args,
                    kwargs or {},
                ],
            },
            "id": 1,
        }
        r = session.post(url, json=payload, timeout=self._pool._timeout)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise from_fault(data["error"])
        return data.get("result")
