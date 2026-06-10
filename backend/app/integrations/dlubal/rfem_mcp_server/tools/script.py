from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.script_tools import execute_rfem_script
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import WRITE


def register_script_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(
        description="Run advanced RFEM Python script. Requires explicit advanced profile approval.",
        annotations=WRITE,
    )
    def run_rfem_script(code: str):
        release = None
        try:
            release = execution_lock.acquire("run_rfem_script")
            output = execute_rfem_script(code, session)
            return success_result(
                "run_rfem_script",
                "RFEM script executed.",
                data={"output": output},
            )
        except TimeoutError as exc:
            return error_result(
                "run_rfem_script",
                "RFEM 当前忙碌。",
                code="RFEM_BUSY",
                detail=str(exc),
            )
        except Exception as exc:
            return error_result(
                "run_rfem_script",
                "RFEM script 执行失败。",
                code="RFEM_SCRIPT_FAILED",
                detail=str(exc),
            )
        finally:
            if release is not None:
                release()
