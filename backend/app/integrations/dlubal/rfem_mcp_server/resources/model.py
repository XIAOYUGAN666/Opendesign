from __future__ import annotations


def register_model_resources(mcp, session) -> None:
    @mcp.resource("rfem://current-model")
    def rfem_current_model() -> dict:
        if not session.is_connected:
            return {"connected": False}
        app = session.get_active_app()
        get_info = getattr(app, "get_application_info", None)
        return {"connected": True, "application": get_info() if get_info else None}
