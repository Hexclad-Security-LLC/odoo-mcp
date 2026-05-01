# odoo-mcp

Multi-tenant [Model Context Protocol](https://modelcontextprotocol.io) server for Odoo. One container serves any number of Odoo tenants — each request carries the target tenant's connection details as headers, injected upstream by your gateway (e.g. LiteLLM virtual keys).

## How it works

The server holds no tenant state. Every tool call carries:

| Header                  | Required | Notes                                                                 |
|-------------------------|----------|-----------------------------------------------------------------------|
| `X-Odoo-Hostname`       | yes      | e.g. `tenant.example.com`. Full URLs are tolerated.                   |
| `X-Odoo-Db-Name`        | no       | Defaults to `<first-dns-label>-db`.                                   |
| `X-Odoo-User`           | yes      | Odoo login.                                                           |
| `X-Odoo-Password`       | yes      | Plaintext over TLS.                                                   |
| `X-Odoo-Allow-Writes`   | no       | `"true"` enables `create` / `write` / `unlink` / `execute_kw`.        |

The server caches an authenticated session + uid per `(hostname, db, user)` tuple (TTL `ODOO_SESSION_TTL`, default 30 min) so a flurry of agent calls don't hammer the Odoo auth endpoint.

## Tools

Read-only (always exposed):

- `search_read(model, domain, fields, limit=50, offset=0, order=None)`
- `read(model, ids, fields)`
- `search_count(model, domain)`
- `fields_get(model, attributes=None)`

Write (requires `X-Odoo-Allow-Writes: true`):

- `create(model, vals)`
- `write(model, ids, vals)`
- `unlink(model, ids)`
- `execute_kw(model, method, args, kwargs=None)`

## Deploy

```bash
git clone https://github.com/Hexclad-Security/odoo-mcp.git
cd odoo-mcp
cp .env.example .env
docker compose up -d --build
```

The compose file joins two external networks (`mcp-backplane`, `odoo-network`) — create them first or edit the file to suit your topology.

## Local development

```bash
uv sync
uv run pytest
uv run python -m odoo_mcp
```

Smoke test against a live tenant:

```bash
MCP_URL=http://127.0.0.1:8000/mcp \
ODOO_HOSTNAME=tenant.example.com \
ODOO_USER=user@example.com \
ODOO_PASSWORD=... \
uv run python scripts/smoke_test.py
```

## Configuration

See `.env.example`. All settings are environment variables; nothing reads from disk.

## License

MIT.
