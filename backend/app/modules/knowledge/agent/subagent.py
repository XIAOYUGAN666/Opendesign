from __future__ import annotations

from collections.abc import Sequence

from langchain_core.tools import BaseTool

from app.modules.knowledge.agent.prompts import KNOWLEDGE_SUBAGENT_PROMPT

KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"


def build_knowledge_subagent(
    knowledge_tools: Sequence[BaseTool],
    interrupt_on: dict | None,
    middleware: Sequence[object] = (),
) -> dict:
    return {
        "name": KNOWLEDGE_SUBAGENT_NAME,
        "description": "检索 OpenDesign 主知识库，回答需要项目文档、PDF、URL、目录资料支撑的问题。",
        "system_prompt": KNOWLEDGE_SUBAGENT_PROMPT,
        "tools": list(knowledge_tools),
        "middleware": list(middleware),
        "interrupt_on": interrupt_on or {},
    }
