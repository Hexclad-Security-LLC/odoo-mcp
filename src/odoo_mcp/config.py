import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    mcp_host: str
    mcp_port: int
    session_ttl: int
    http_timeout: int
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            mcp_host=os.environ.get("MCP_HOST", "0.0.0.0"),
            mcp_port=int(os.environ.get("MCP_PORT", "8000")),
            session_ttl=int(os.environ.get("ODOO_SESSION_TTL", "1800")),
            http_timeout=int(os.environ.get("ODOO_HTTP_TIMEOUT", "30")),
            log_level=os.environ.get("LOG_LEVEL", "INFO"),
        )
