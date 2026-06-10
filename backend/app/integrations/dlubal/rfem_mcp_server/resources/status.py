from __future__ import annotations


def register_status_resources(mcp, settings, session, execution_lock) -> None:
    @mcp.resource("rfem://status")
    def rfem_status() -> dict:
        return {
            "rfem_api_connected": session.is_connected,
            "busy": execution_lock._lock.locked(),
            "script_tool_available": settings.enable_script_tool,
            "auth_required": settings.require_auth,
        }
