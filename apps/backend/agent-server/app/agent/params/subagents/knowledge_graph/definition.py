from __future__ import annotations

from deepagents import FilesystemPermission
from langchain.agents.structured_output import ToolStrategy
from langchain_deepseek import ChatDeepSeek

import app.agent.params.subagents.knowledge_graph.middleware as knowledge_middleware
import app.agent.params.subagents.knowledge_graph.retrieval as retrieval
import app.agent.params.subagents.knowledge_graph.tools as tools
from app.agent.params.subagents.knowledge_graph.prompts import DESCRIPTION, SYSTEM_PROMPT
from app.agent.params.subagents.knowledge_graph.schemas import ResearchResult


def _create_model() -> ChatDeepSeek:
    return retrieval._get_model()


def _create_middleware() -> list[object]:
    return knowledge_middleware._create_middleware()


def _create_tools() -> list[object]:
    return tools._create_tools()


def create_knowledge_graph_researcher() -> dict[str, object]:
    return {
        "name": "knowledge-graph-researcher",
        "description": DESCRIPTION,
        "system_prompt": SYSTEM_PROMPT,
        "tools": _create_tools(),
        "model": _create_model(),
        "middleware": _create_middleware(),
        "permissions": [
            FilesystemPermission(
                operations=["write"],
                paths=["/**"],
                mode="deny",
            )
        ],
        "response_format": ToolStrategy(ResearchResult),
    }
