from __future__ import annotations

from app.agent.params.subagents.knowledge_graph_researcher import (
    create_knowledge_graph_researcher,
)


def create_subagents_param() -> list[dict]:
    return [
        {
            "name": "context-researcher",
            "description": "Inspect available context sources and return a concise evidence summary.",
            "system_prompt": "Use only available context sources. Return a concise evidence summary with caveats.",
        },
        create_knowledge_graph_researcher(),
    ]
