from mcp.server.fastmcp import FastMCP

from .config import Settings
from .logging_setup import configure
from .odoo.client import OdooClient
from .odoo.session import SessionPool
from .tenant import describe_allowlist
from .tools import read as read_tools
from .tools import write as write_tools


def build(settings: Settings | None = None) -> FastMCP:
    settings = settings or Settings.from_env()
    log = configure(settings.log_level)

    mcp = FastMCP("odoo-multi", host=settings.mcp_host, port=settings.mcp_port)
    pool = SessionPool(ttl_seconds=settings.session_ttl, http_timeout=settings.http_timeout)
    client = OdooClient(pool)

    read_tools.register(mcp, client)
    write_tools.register(mcp, client)

    log.info(
        "server configured",
        extra={"tenant": "-", "host": settings.mcp_host, "port": settings.mcp_port},
    )
    level, message = describe_allowlist()
    log.log(level, message)
    return mcp


def run() -> None:
    mcp = build()
    mcp.run(transport="streamable-http")
