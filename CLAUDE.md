# CLAUDE.md

Internal notes for future Claude Code sessions on this repo.

## Design

- **Stateless, header-driven multi-tenant.** No DB, no service tokens, no registry. The upstream gateway (LiteLLM virtual keys) authenticates the caller and injects per-tenant Odoo creds as `X-Odoo-*` headers on every request.
- **Write tools are gated per-request** by `X-Odoo-Allow-Writes: true`. The gate is a header, not an env flag, so the gateway controls write access per virtual key.
- **`ODOO_ALLOWED_HOSTS` pins the hosts** `X-Odoo-Hostname` may name (`host` or `host:port`, exact match, no suffix match). Unset or blank allows any; a value that lists no hosts refuses every request. It is the defence if a caller ever overrides the gateway's static headers.
- **Repeated `X-Odoo-*` headers are refused** (`DuplicateHeaderError`). LiteLLM can forward a caller's `x-mcp-<server>-x-odoo-*` next to the static header, and `.get()` returns the first copy.
- **JSON-RPC posts never follow redirects**: a 3xx from an allowed host would re-send the password elsewhere.
- **Session+uid cache** keyed by `(base_url, db, user)` with TTL. Auth round-trip avoided across calls.
- **`X-Odoo-Hostname` may carry scheme and port** (`http://odoo-web:8069`). `Tenant.base_url` preserves them; bare hostnames default to `https`. Never rebuild URLs from `Tenant.hostname` — that drops the scheme/port.

## Module map

- `src/odoo_mcp/tenant.py` — pure header parsing, `normalize_base_url`, `derive_db_name`, `Tenant` dataclass.
- `src/odoo_mcp/odoo/session.py` — TTL-cached `requests.Session` + uid per tenant tuple.
- `src/odoo_mcp/odoo/client.py` — JSON-RPC `execute_kw` + Odoo fault → typed exception mapping.
- `src/odoo_mcp/odoo/errors.py` — `OdooError` hierarchy.
- `src/odoo_mcp/tools/read.py` — read-only tools (always registered).
- `src/odoo_mcp/tools/write.py` — write tools (always registered; each call checks `X-Odoo-Allow-Writes` and raises `WritesNotAllowedError` if not enabled).
- `src/odoo_mcp/server.py` — `FastMCP` instance + `mcp.run(transport="streamable-http")`.

## Conventions

- No comments unless WHY is non-obvious.
- Errors at boundaries (header parse, JSON-RPC fault). Trust internal code.
- Tests cover everything that doesn't touch a live Odoo. `tests/` has no network access.
- Never add psycopg2, registry tables, or service tokens — those are explicit non-goals.
- Public repo. No secrets in code. `.env.example` only.

## Running tests

```bash
uv run pytest
```

## Auth contract test

The header contract is the public API. If you change `tenant.py`, update `tests/test_tenant.py` and the README header table.
