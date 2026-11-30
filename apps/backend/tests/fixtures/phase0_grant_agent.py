from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt


class GrantState(TypedDict, total=False):
    probe: str
    grants: list[dict[str, str]]
    allowed: bool
    completed: bool


def request_grant(state: GrantState) -> dict[str, object]:
    response = interrupt(
        {
            "kind": "approval_required",
            "allowed_options": ["deny", "once", "thread"],
            "action_hash": "fixed-fixture-action",
        }
    )
    if (
        not isinstance(response, dict)
        or set(response) != {"interrupt_id", "option_id"}
        or not isinstance(response["interrupt_id"], str)
        or response["option_id"] not in {"deny", "once", "thread"}
    ):
        raise ValueError("invalid approval response")
    grants = list(state.get("grants", []))
    if response["option_id"] == "thread":
        record = {
            "source_interrupt_id": response["interrupt_id"],
            "descriptor_hash": "fixed-server-descriptor",
        }
        if record not in grants:
            grants.append(record)
    return {"grants": grants, "allowed": response["option_id"] != "deny"}


def builder(side_effect=None) -> StateGraph:
    def execute(state: GrantState) -> dict[str, bool]:
        if state.get("allowed") and side_effect is not None:
            side_effect()
        return {"completed": True}

    result = StateGraph(GrantState)
    result.add_node("authorize", request_grant)
    result.add_node("execute", execute)
    result.add_edge(START, "authorize")
    result.add_edge("authorize", "execute")
    result.add_edge("execute", END)
    return result


graph = builder().compile()
