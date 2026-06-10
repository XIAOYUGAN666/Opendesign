from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_RFEM_EXE = r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe"


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class RFEMServerSettings:
    api_key: str
    api_key_name: str = "default"
    api_url: str = "127.0.0.1"
    internal_token: str | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    path: str = "/mcp"
    transport: str = "streamable-http"
    rfem_exe: str = DEFAULT_RFEM_EXE
    require_auth: bool = True
    lock_wait_timeout_seconds: float = 15.0
    start_timeout_seconds: float = 60.0
    connect_attempt_timeout_seconds: float = 8.0
    enable_script_tool: bool = False
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> RFEMServerSettings:
        token = os.environ.get("RFEM_MCP_INTERNAL_TOKEN")
        return cls(
            api_key=os.environ.get("RFEM_API_KEY") or os.environ.get("API_KEY") or "",
            api_key_name=os.environ.get("RFEM_API_KEY_NAME") or "default",
            api_url=os.environ.get("RFEM_API_URL") or "127.0.0.1",
            internal_token=token,
            host=os.environ.get("RFEM_MCP_HOST") or "127.0.0.1",
            port=int(os.environ.get("RFEM_MCP_PORT") or "8000"),
            path=os.environ.get("RFEM_MCP_PATH") or "/mcp",
            transport=os.environ.get("RFEM_MCP_TRANSPORT") or "streamable-http",
            rfem_exe=os.environ.get("RFEM_EXE_PATH") or DEFAULT_RFEM_EXE,
            require_auth=_bool_env("RFEM_MCP_REQUIRE_AUTH", bool(token)),
            lock_wait_timeout_seconds=float(os.environ.get("RFEM_LOCK_WAIT_SECONDS") or "15"),
            start_timeout_seconds=float(os.environ.get("RFEM_START_TIMEOUT_SECONDS") or "60"),
            connect_attempt_timeout_seconds=float(
                os.environ.get("RFEM_CONNECT_ATTEMPT_TIMEOUT_SECONDS") or "8"
            ),
            enable_script_tool=_bool_env("RFEM_ENABLE_SCRIPT_TOOL", False),
            log_level=os.environ.get("RFEM_MCP_LOG_LEVEL") or "INFO",
        )
