from __future__ import annotations

from langchain_core.tools import tool


@tool
def read_context_status() -> str:
    """Read the current mainline context acquisition status."""
    return (
        "Context acquisition is available through thread state, skills, files, memory, "
        "read-only tools, MCP read tools, and retriever tools when configured."
    )


@tool
def search_project_knowledge(query: str) -> str:
    """Search configured project knowledge sources for relevant context.

    Args:
        query: A concise search query for project or specification knowledge.
    """
    return (
        "No retriever index is configured in this local MVP. "
        "Continue with auditable assumptions and cite this tool result."
    )


def create_native_tools() -> list:
    return [read_context_status, search_project_knowledge]
