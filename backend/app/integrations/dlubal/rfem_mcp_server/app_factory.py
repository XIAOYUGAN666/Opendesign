from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.rfem.locking import RFEMExecutionLock
from app.integrations.dlubal.rfem_mcp_server.rfem.session import RFEMSession
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def create_app(
    settings: RFEMServerSettings | None = None,
    *,
    application_cls: type | None = None,
):
    from fastmcp import FastMCP

    settings = settings or RFEMServerSettings.from_env()
    mcp = FastMCP("dlubal-rfem")
    session = RFEMSession(settings, application_cls=application_cls)
    execution_lock = RFEMExecutionLock(
        wait_timeout_seconds=getattr(settings, "lock_wait_timeout_seconds", 15.0),
    )

    from app.integrations.dlubal.rfem_mcp_server.prompts.workflows import register_prompts
    from app.integrations.dlubal.rfem_mcp_server.resources.model import register_model_resources
    from app.integrations.dlubal.rfem_mcp_server.resources.schemas import register_schema_resources
    from app.integrations.dlubal.rfem_mcp_server.resources.status import register_status_resources
    from app.integrations.dlubal.rfem_mcp_server.tools.analysis import register_analysis_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import register_lifecycle_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.modeling import register_modeling_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.objects import register_object_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.schemas import register_schema_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.script import register_script_tools

    register_lifecycle_tools(mcp, settings, session, execution_lock)
    register_schema_tools(mcp)
    register_object_tools(mcp, session, execution_lock)
    register_modeling_tools(mcp, session, execution_lock)
    register_analysis_tools(mcp, session, execution_lock)
    if settings.enable_script_tool:
        register_script_tools(mcp, session, execution_lock)
    if hasattr(mcp, "resource"):
        register_status_resources(mcp, settings, session, execution_lock)
        register_schema_resources(mcp)
        register_model_resources(mcp, session)
    if hasattr(mcp, "prompt"):
        register_prompts(mcp)
    return mcp
