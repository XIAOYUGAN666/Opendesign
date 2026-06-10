from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result

READ = {"readOnlyHint": True, "destructiveHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": True}


def _with_rfem_lock(action: str, execution_lock, fn):
    release = None
    try:
        release = execution_lock.acquire(action)
        return fn()
    except TimeoutError as exc:
        return error_result(action, "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
    except Exception as exc:
        return error_result(
            action,
            "RFEM 操作失败。",
            code="RFEM_OPERATION_FAILED",
            detail=str(exc),
        )
    finally:
        if release is not None:
            release()


def register_lifecycle_tools(mcp, settings, session, execution_lock) -> None:
    @mcp.tool(description="Returns RFEM MCP server health status.", annotations=READ)
    def health_check():
        return success_result(
            "health_check",
            "RFEM MCP server health returned.",
            data={
                "rfem_api_connected": session.is_connected,
                "busy": execution_lock._lock.locked(),
                "script_tool_available": settings.enable_script_tool,
                "auth_required": settings.require_auth,
            },
            meta={"connector_id": "rfem", "risk_level": "read"},
        )

    @mcp.tool(description="Start RFEM 6 if needed and connect to the RFEM API.", annotations=WRITE)
    def start_rfem():
        return _with_rfem_lock(
            "start_rfem",
            execution_lock,
            lambda: success_result(
                "start_rfem",
                "RFEM API connected.",
                data={"api_connected": session.get_active_app() is not None},
                meta={"connector_id": "rfem", "risk_level": "high"},
            ),
        )

    @mcp.tool(description="Close all open RFEM models without saving changes.", annotations=WRITE)
    def close_all_models():
        def run():
            app = session.get_active_app()
            if hasattr(app, "close_all_models"):
                app.close_all_models(save_changes=False)
            return success_result("close_all_models", "All models were closed.", data={})

        return _with_rfem_lock("close_all_models", execution_lock, run)

    @mcp.tool(description="Create a new RFEM model.", annotations=WRITE)
    def create_model(model_name: str):
        def run():
            session.get_active_app().create_model(name=model_name)
            return success_result(
                "create_model",
                f"Model {model_name} was created.",
                data={"model_name": model_name},
            )

        return _with_rfem_lock("create_model", execution_lock, run)
