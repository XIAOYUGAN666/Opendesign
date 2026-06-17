from __future__ import annotations

from pathlib import Path
from typing import Any

from deepagents import create_deep_agent

from app.agent.model import get_model_name
from app.agent.permissions import build_interrupt_policy
from app.agent.tool_loader import load_enabled_tools
from app.observability.tracing import configure_tracing
from app.tool_registry.reader import read_tool_registry


PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    configure_tracing()
    registry = read_tool_registry()
    tools = await load_enabled_tools(registry)
    interrupt_on = build_interrupt_policy(registry.enabled_tools())

    return create_deep_agent(
        model=get_model_name(),
        tools=tools,
        instructions=load_system_prompt(),
        interrupt_on=interrupt_on,
    )
