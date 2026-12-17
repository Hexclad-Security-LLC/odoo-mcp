# odoo-mcp

[![CI](https://github.com/Hexclad-Security/odoo-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/Hexclad-Security/odoo-mcp/actions/workflows/ci.yml)

Multi-tenant [Model Context Protocol](https://modelcontextprotocol.io) server for Odoo. One container serves any number of Odoo tenants — each request carries the target tenant's connection details as headers, injected upstream by your gateway (e.g. LiteLLM virtual keys).

## How it works

The server holds no tenant state. Every tool call carries:

| Header                  | Required | Notes                                                                 |
|-------------------------|----------|-----------------------------------------------------------------------|
| `X-Odoo-Hostname`       | yes      | Hostname or URL. Scheme and port are respected: `http://odoo-web:8069` connects over plain HTTP on 8069. A bare hostname (`tenant.example.com`) defaults to `https` on 443. Paths are ignored. Must be allowed by `ODOO_ALLOWED_HOSTS` when that is set: a `host` entry allows any port, a `host:port` entry only that port. |
| `X-Odoo-Db-Name`        | no       | Defaults to `<first-dns-label>-db`.                                   |
| `X-Odoo-User`           | yes      | Odoo login.                                                           |
| `X-Odoo-Password`       | yes      | Plaintext over TLS.                                                   |
| `X-Odoo-Allow-Writes`   | no       | `"true"` enables `create` / `write` / `unlink` / `execute_kw`.        |

Each `X-Odoo-*` header may appear at most once. A request carrying two copies of any `X-Odoo-*` header, known or not, in any letter case, is refused, so a gateway that forwards a caller's copy next to its own static one cannot have the caller's win.

**Host allow-list.** Set `ODOO_ALLOWED_HOSTS` (comma-separated `host` or `host:port`, e.g. `odoo-web:8069`) and any `X-Odoo-Hostname` outside it is refused before a connection is made. Unset, empty or whitespace-only allows any host; a value of only commas refuses every request. An entry containing literal quote characters, a scheme, a path or a non-numeric port (`http://odoo-web:8069`, `odoo-web:abc`) can never match; other entries in the list still work, so a list made only of such entries refuses every request. The effective list is logged at startup, with an ERROR when it can never match, and hosts refused for not matching a configured entry are logged at WARNING with their `host:port` (never the password). Set it in production: if a caller can ever inject or override `X-Odoo-*` headers at the gateway, this stops it from sending the stored Odoo password to a host it controls.

The server caches an authenticated session + uid per `(base URL, db, user)` tuple (TTL `ODOO_SESSION_TTL`, default 30 min) so a flurry of agent calls don't hammer the Odoo auth endpoint.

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
git clone https://github.com/Hexclad-Security/odoo-mcp.git /opt/mcp-servers/odoo-mcp
cd /opt/mcp-servers/odoo-mcp
cp .env.example .env
docker compose up -d --build
```

The compose file joins two external networks (`mcp-backplane`, `odoo-network`) — create them first or edit the file to suit your topology:

```bash
docker network create mcp-backplane
# odoo-network is created by your odoo-erp stack
```

The image bakes its dependencies — the container does **not** `pip install` on startup. Rebuild with `docker compose up -d --build` after pulling. Container exposes port 8000 internally; expose it via your gateway, not directly.

### Migrating from a previous deployment

If you're replacing an older `mcp-odoo` service that bind-mounted source from `/opt/mcp-servers/mcp-odoo-multi/`:

1. Stop the old service: `docker compose stop mcp-odoo && docker compose rm -f mcp-odoo`.
2. Drop `NEXUS_REGISTRY_DSN` and `NEXUS_MASTER_KEY` from your env file — this server doesn't use them.
3. Either replace the old `mcp-odoo` block in your existing compose with the one in this repo, or run this repo as its own compose project on the same external networks.
4. `docker compose up -d --build`.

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
