from mcp.server.fastmcp import Context, FastMCP

from ..odoo.client import OdooClient
from ..tenant import Tenant, from_headers


class WritesNotAllowedError(PermissionError):
    pass


def _resolve(ctx: Context) -> Tenant:
    tenant = from_headers(ctx.request_context.request.headers)
    if not tenant.allow_writes:
        raise WritesNotAllowedError(
            "Write tools are disabled for this caller. "
            "Set X-Odoo-Allow-Writes: true to enable."
        )
    return tenant


def register(mcp: FastMCP, client: OdooClient) -> None:
    @mcp.tool()
    def create(model: str, vals: dict, ctx: Context = None):
        """Create a record. Returns the new record ID."""
        tenant = _resolve(ctx)
        return client.execute_kw(tenant, model, "create", [vals])

    @mcp.tool()
    def write(model: str, ids: list, vals: dict, ctx: Context = None):
        """Update records. Returns true on success."""
        tenant = _resolve(ctx)
        return client.execute_kw(tenant, model, "write", [ids, vals])

    @mcp.tool()
    def unlink(model: str, ids: list, ctx: Context = None):
        """Delete records. Returns true on success."""
        tenant = _resolve(ctx)
        return client.execute_kw(tenant, model, "unlink", [ids])

    @mcp.tool()
    def execute_kw(
        model: str,
        method: str,
        args: list,
        kwargs: dict | None = None,
        ctx: Context = None,
    ):
        """Generic passthrough for any Odoo model method (write-gated)."""
        tenant = _resolve(ctx)
        return client.execute_kw(tenant, model, method, args, kwargs)
