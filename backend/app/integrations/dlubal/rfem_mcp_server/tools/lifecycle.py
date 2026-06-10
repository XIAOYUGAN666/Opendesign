from __future__ import annotations

import os
import subprocess
import time

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.session import RFEMConnectionTimeoutError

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
                "rfem_process_running": _is_rfem_running(),
                "rfem_api_connected": session.check_connected(timeout_seconds=1.0),
                "busy": execution_lock._lock.locked(),
                "script_tool_available": settings.enable_script_tool,
                "auth_required": settings.require_auth,
                "rfem_exe": settings.rfem_exe,
            },
            meta={"connector_id": "rfem", "risk_level": "read"},
        )

    @mcp.tool(description="Start RFEM 6 if needed and connect to the RFEM API.", annotations=WRITE)
    def start_rfem():
        return _with_rfem_lock(
            "start_rfem",
            execution_lock,
            lambda: _start_rfem(settings, session),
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


def _start_rfem(settings, session):
    already_running = _is_rfem_running()
    if not already_running:
        if not os.path.exists(settings.rfem_exe):
            return error_result(
                "start_rfem",
                "RFEM 6 可执行文件未找到。",
                code="RFEM_EXE_NOT_FOUND",
                detail=f"RFEM executable not found at: {settings.rfem_exe}",
                data={"rfem_exe": settings.rfem_exe},
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        try:
            subprocess.Popen(
                [settings.rfem_exe],
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
            )
        except Exception as exc:
            return error_result(
                "start_rfem",
                "RFEM 6 启动失败。",
                code="RFEM_START_FAILED",
                detail=str(exc),
                data={"rfem_exe": settings.rfem_exe},
                meta={"connector_id": "rfem", "risk_level": "high"},
            )

    deadline = time.monotonic() + max(float(settings.start_timeout_seconds), 1.0)
    last_error = ""
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        try:
            session.connect(
                timeout_seconds=min(
                    max(float(settings.connect_attempt_timeout_seconds), 0.5),
                    max(remaining, 0.5),
                )
            )
            elapsed = max(float(settings.start_timeout_seconds) - remaining, 0.0)
            message = (
                "RFEM 6 API 已连接。"
                if already_running
                else "RFEM 6 已启动，API 已连接。"
            )
            return success_result(
                "start_rfem",
                message,
                data={
                    "api_connected": True,
                    "rfem_process_running": True,
                    "elapsed_seconds": round(elapsed, 1),
                },
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        except RFEMConnectionTimeoutError as exc:
            last_error = str(exc)
        except Exception as exc:
            last_error = str(exc)
        time.sleep(min(2.0, max(deadline - time.monotonic(), 0.0)))

    if _is_rfem_running():
        return error_result(
            "start_rfem",
            "RFEM 6 进程正在运行，但 API 尚不可连接。",
            code="RFEM_API_NOT_REACHABLE",
            detail=last_error or "Timed out waiting for RFEM API.",
            data={
                "rfem_process_running": True,
                "start_timeout_seconds": settings.start_timeout_seconds,
            },
            meta={"connector_id": "rfem", "risk_level": "high"},
        )

    return error_result(
        "start_rfem",
        "RFEM 6 未能启动。",
        code="RFEM_START_FAILED",
        detail=last_error or "RFEM process was not found after startup wait.",
        data={
            "rfem_process_running": False,
            "rfem_exe": settings.rfem_exe,
        },
        meta={"connector_id": "rfem", "risk_level": "high"},
    )


def _is_rfem_running() -> bool:
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq RFEM6.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception:
        return False
    return "RFEM6.exe" in result.stdout
