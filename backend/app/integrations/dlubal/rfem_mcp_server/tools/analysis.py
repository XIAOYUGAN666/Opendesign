from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import READ, WRITE, _with_rfem_lock


def _call_if_available(app, method_name: str, *args, **kwargs):
    method = getattr(app, method_name, None)
    if method is None:
        return None
    return method(*args, **kwargs)


def register_analysis_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(description="Run RFEM plausibility check.", annotations=WRITE)
    def plausibility_check():
        return _with_rfem_lock(
            "plausibility_check",
            execution_lock,
            lambda: success_result(
                "plausibility_check",
                "Plausibility check completed.",
                data=_call_if_available(session.get_active_app(), "plausibility_check"),
            ),
        )

    @mcp.tool(description="Generate RFEM mesh.", annotations=WRITE)
    def generate_mesh():
        return _with_rfem_lock(
            "generate_mesh",
            execution_lock,
            lambda: success_result(
                "generate_mesh",
                "Mesh generation completed.",
                data=_call_if_available(session.get_active_app(), "generate_mesh"),
            ),
        )

    @mcp.tool(description="Calculate all RFEM load cases and combinations.", annotations=WRITE)
    def calculate_all():
        return _with_rfem_lock(
            "calculate_all",
            execution_lock,
            lambda: success_result(
                "calculate_all",
                "RFEM calculation completed.",
                data=_call_if_available(session.get_active_app(), "calculate_all"),
            ),
        )

    @mcp.tool(description="Return whether the active RFEM model has results.", annotations=READ)
    def has_results():
        try:
            result = _call_if_available(session.get_active_app(), "has_results")
            return success_result(
                "has_results",
                "RFEM result status returned.",
                data={"has_results": bool(result)},
            )
        except Exception as exc:
            return error_result(
                "has_results",
                "读取 RFEM 结果状态失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )

    @mcp.tool(description="Return a RFEM result table.", annotations=READ)
    def get_result_table(table: str, options: dict[str, Any] | None = None):
        try:
            result = _call_if_available(
                session.get_active_app(),
                "get_result_table",
                table,
                options or {},
            )
            return success_result("get_result_table", "RFEM result table returned.", data=result)
        except Exception as exc:
            return error_result(
                "get_result_table",
                "读取 RFEM 结果表失败。",
                code="RFEM_OPERATION_FAILED",
                detail=str(exc),
            )
