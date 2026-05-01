from mcp.server.fastmcp import Context, FastMCP

from ..odoo.client import OdooClient
from ..tenant import from_headers


def register(mcp: FastMCP, client: OdooClient) -> None:
    @mcp.tool()
    def search_read(
        model: str,
        domain: list,
        fields: list,
        limit: int = 50,
        offset: int = 0,
        order: str | None = None,
        ctx: Context = None,
    ):
        """Search and read records in a single call. Mirrors Odoo's search_read."""
        tenant = from_headers(ctx.request_context.request.headers)
        kw = {"fields": fields, "limit": limit, "offset": offset}
        if order:
            kw["order"] = order
        return client.execute_kw(tenant, model, "search_read", [domain], kw)

    @mcp.tool()
    def read(model: str, ids: list, fields: list, ctx: Context = None):
        """Read specific records by ID."""
        tenant = from_headers(ctx.request_context.request.headers)
        return client.execute_kw(tenant, model, "read", [ids], {"fields": fields})

    @mcp.tool()
    def search_count(model: str, domain: list, ctx: Context = None):
        """Count records matching a domain."""
        tenant = from_headers(ctx.request_context.request.headers)
        return client.execute_kw(tenant, model, "search_count", [domain])

    @mcp.tool()
    def fields_get(model: str, attributes: list | None = None, ctx: Context = None):
        """Get field definitions for a model."""
        tenant = from_headers(ctx.request_context.request.headers)
        kw = {"attributes": attributes} if attributes else {}
        return client.execute_kw(tenant, model, "fields_get", [], kw)
