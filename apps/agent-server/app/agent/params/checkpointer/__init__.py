from __future__ import annotations


CHECKPOINTER_REASON = (
    "Runtime-owned: LangGraph Agent Server manages checkpointing for production runs. "
    "Graph code must not implement a custom checkpoint store."
)
