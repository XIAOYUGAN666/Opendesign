from __future__ import annotations


def create_subagents_param() -> list[dict]:
    return [
        {
            "name": "context-researcher",
            "description": "Inspect available context sources and return a concise evidence summary.",
            "system_prompt": (
                "Use only available context sources. Return known facts, missing facts, "
                "assumptions, citations, and risks."
            ),
        }
    ]
