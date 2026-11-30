from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class InterruptState(TypedDict, total=False):
    value: str
    responses: Annotated[list[dict[str, object]], list.__add__]


def test_public_interrupt_is_json_persistent_and_restarts_the_same_node() -> None:
    """A Phase 6 response must target the real durable LangGraph interrupt id."""

    calls: list[str] = []

    def approval_node(_: InterruptState) -> InterruptState:
        calls.append("approval-node")
        response = interrupt({"kind": "approval_required", "schema_version": 1})
        return {"responses": [{"response": response}]}

    builder = StateGraph(InterruptState)
    builder.add_node("approval", approval_node)
    builder.add_edge(START, "approval")
    builder.add_edge("approval", END)
    saver = InMemorySaver()
    config = {"configurable": {"thread_id": "phase6-characterization"}}

    first_graph = builder.compile(checkpointer=saver)
    first = first_graph.invoke({}, config, durability="sync")
    interrupt_id = first["__interrupt__"][0].id

    assert isinstance(interrupt_id, str)
    assert interrupt_id
    assert calls == ["approval-node"]

    restarted_graph = builder.compile(checkpointer=saver)
    pending = restarted_graph.get_state(config)
    assert pending.tasks[0].interrupts[0].id == interrupt_id

    finished = restarted_graph.invoke(
        Command(resume={"interrupt_id": interrupt_id, "decisions": []}),
        config,
        durability="sync",
    )

    assert calls == ["approval-node", "approval-node"]
    assert finished["responses"] == [
        {"response": {"interrupt_id": interrupt_id, "decisions": []}}
    ]


def test_public_parallel_resume_is_keyed_by_each_real_interrupt_id() -> None:
    """Parallel Phase 6 responses are one map keyed by LangGraph's ids."""

    def request(slot: str):
        def node(_: InterruptState) -> InterruptState:
            response = interrupt({"slot": slot})
            return {"responses": [{"slot": slot, "response": response}]}

        return node

    builder = StateGraph(InterruptState)
    builder.add_node("left", request("left"))
    builder.add_node("right", request("right"))
    builder.add_edge(START, "left")
    builder.add_edge(START, "right")
    builder.add_edge("left", END)
    builder.add_edge("right", END)
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "phase6-parallel-characterization"}}

    first = graph.invoke({}, config, durability="sync")
    interrupt_ids = [item.id for item in first["__interrupt__"]]
    responses = {
        interrupt_id: {"answer": index}
        for index, interrupt_id in enumerate(interrupt_ids)
    }

    finished = graph.invoke(Command(resume=responses), config, durability="sync")

    assert {item["response"]["answer"] for item in finished["responses"]} == {0, 1}
