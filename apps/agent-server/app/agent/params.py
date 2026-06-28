from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from deepagents import FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend

from app.agent.mcp import MissingMcpServerConfigMiddleware, load_mcp_tools
from app.agent.models import RuntimeModelMiddleware, create_enabled_model_catalog
from app.agent.permissions import create_interrupt_on
from app.agent.schemas import MainlineArtifact, MainlineRuntimeContext
from app.agent.subagents import create_subagents
from app.agent.tools import create_native_tools
from app.settings import Settings


AGENT_SERVER_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = AGENT_SERVER_ROOT / "skills"
SKILLS_MOUNT = "/skills/"

SYSTEM_PROMPT = """You are the Opendesign production mainline agent.
Use Deep Agents planning, skills, files, subagents, tools, and HITL.
Prefer context acquisition before interrupting the user.
Only interrupt for user-owned decisions, missing MCP server availability, authorization, or side-effect approval.
Return structured artifacts with known facts, missing facts, assumptions, citations, risks, approval-required actions, and next actions."""


def create_mainline_backend() -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
        },
    )


def create_mainline_filesystem_permissions() -> list[FilesystemPermission]:
    return [
        FilesystemPermission(
            operations=["write"],
            paths=[f"{SKILLS_MOUNT}**"],
            mode="deny",
        )
    ]


async def assemble_mainline_params(
    *,
    settings: Settings,
    mcp_server_config: dict[str, dict[str, str]],
    logger: logging.Logger,
) -> dict[str, Any]:
    models = create_enabled_model_catalog(settings)
    native_tools = create_native_tools()
    mcp_tools = await load_mcp_tools(mcp_server_config)
    tools = [*native_tools, *mcp_tools]
    tool_names = [str(getattr(tool, "name", "")) for tool in tools]

    return {
        "model": models[settings.default_model_id],
        "tools": tools,
        "system_prompt": SYSTEM_PROMPT,
        "middleware": [
            MissingMcpServerConfigMiddleware(set(mcp_server_config)),
            RuntimeModelMiddleware(models, settings, logger),
        ],
        "subagents": create_subagents(),
        "backend": create_mainline_backend(),
        "skills": [SKILLS_MOUNT],
        "permissions": create_mainline_filesystem_permissions(),
        "interrupt_on": create_interrupt_on(tool_names),
        "response_format": MainlineArtifact,
        "context_schema": MainlineRuntimeContext,
    }
