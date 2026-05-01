"""
Smoke test for odoo-mcp. Speaks the header-driven protocol — pass tenant
creds via env vars and the script injects them as X-Odoo-* headers.

Usage:
  MCP_URL=http://127.0.0.1:8000/mcp \\
  ODOO_HOSTNAME=tenant.example.com \\
  ODOO_USER=user@example.com \\
  ODOO_PASSWORD=... \\
  python scripts/smoke_test.py

Set ODOO_ALLOW_WRITES=true to additionally exercise create/unlink against
res.partner (creates a row called 'odoo-mcp smoke test' and immediately
deletes it).
"""

import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = os.environ.get("MCP_URL", "http://127.0.0.1:8000/mcp")
HOSTNAME = os.environ["ODOO_HOSTNAME"]
USER = os.environ["ODOO_USER"]
PASSWORD = os.environ["ODOO_PASSWORD"]
DB_NAME = os.environ.get("ODOO_DB_NAME")
ALLOW_WRITES = os.environ.get("ODOO_ALLOW_WRITES", "false")

HEADERS = {
    "X-Odoo-Hostname": HOSTNAME,
    "X-Odoo-User": USER,
    "X-Odoo-Password": PASSWORD,
    "X-Odoo-Allow-Writes": ALLOW_WRITES,
}
if DB_NAME:
    HEADERS["X-Odoo-Db-Name"] = DB_NAME


async def main():
    print(f"Connecting to {URL} as {USER}@{HOSTNAME}")
    async with (
        streamablehttp_client(URL, headers=HEADERS) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        print("Session initialized.\n")

        tools = await session.list_tools()
        print(f"Tools advertised: {[t.name for t in tools.tools]}\n")

        print("Calling search_count(crm.lead, [])...")
        result = await session.call_tool(
            "search_count",
            {"model": "crm.lead", "domain": []},
        )
        print("Result:", result.content)

        print("\nCalling search_read(res.users, limit=3)...")
        result = await session.call_tool(
            "search_read",
            {
                "model": "res.users",
                "domain": [],
                "fields": ["id", "name", "login"],
                "limit": 3,
            },
        )
        print("Result:", result.content)

        if ALLOW_WRITES.lower() == "true":
            print("\nWrite path enabled — creating + deleting a throwaway res.partner...")
            created = await session.call_tool(
                "create",
                {"model": "res.partner", "vals": {"name": "odoo-mcp smoke test"}},
            )
            print("Created:", created.content)

            new_id = _extract_int(created.content)
            if new_id is not None:
                deleted = await session.call_tool(
                    "unlink",
                    {"model": "res.partner", "ids": [new_id]},
                )
                print("Deleted:", deleted.content)


def _extract_int(content) -> int | None:
    """FastMCP wraps tool results as TextContent. Pull the int out."""
    for item in content or []:
        text = getattr(item, "text", None)
        if text is None:
            continue
        try:
            return int(text)
        except ValueError:
            continue
    return None


if __name__ == "__main__":
    asyncio.run(main())
