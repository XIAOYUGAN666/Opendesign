from __future__ import annotations

from app.agent.params.subagents.knowledge_graph_researcher import (
    create_knowledge_graph_researcher,
)


def create_subagents_param() -> list[dict]:
    return [create_knowledge_graph_researcher()]
