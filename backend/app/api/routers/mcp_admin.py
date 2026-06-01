from __future__ import annotations

import asyncio
import os

from fastapi import APIRouter

import app.api.deps as deps
from app.agent.tools.policy import ToolPolicy

router = APIRouter()


@router.get("/api/admin/mcp/rfem")
async def get_admin_rfem_mcp_config():
    return {
        "name": "rfem",
        "transport": "http",
        "url": os.getenv("RFEM_MCP_URL", deps.SETTINGS.rfem_mcp_url),
        "enabled": True,
        "timeout_seconds": 20.0,
        "retries": 2,
    }


@router.post("/api/admin/mcp/rfem/test")
async def test_admin_rfem_mcp_connection():
    url = os.getenv("RFEM_MCP_URL", deps.SETTINGS.rfem_mcp_url)
    return await asyncio.to_thread(deps.probe_http_url, url, 3.0)


@router.get("/api/admin/mcp/tools")
async def list_admin_mcp_tools():
    default_policies = [
        ToolPolicy(
            server="rfem",
            tool_name="rfem_get_model_info",
            risk_level="read",
            requires_confirmation=False,
        ),
        ToolPolicy(
            server="rfem",
            tool_name="rfem_create_member_load",
            risk_level="high",
            requires_confirmation=True,
        ),
    ]
    return {"items": [policy.to_dict() for policy in default_policies]}


@router.get("/api/admin/mcp/audit")
async def list_admin_mcp_audit():
    return {"items": await asyncio.to_thread(deps.admin_store().list_tool_audit_logs)}
