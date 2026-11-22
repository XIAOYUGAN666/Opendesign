"""Single-metric offline evaluators for observed task/answer outputs."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import ToolMessage
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.dependencies import knowledge_tasks
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeContext, KnowledgeDelivery


def extract_observed_agent_output(state: dict[str, Any]) -> dict[str, Any]:
    """Observe the task packet and final answer at their native message IDs."""
    final = state["messages"][-1]
    calls = knowledge_tasks(state["messages"])
    tasks = {}
    for message in state["messages"]:
        if not isinstance(message, ToolMessage) or message.tool_call_id not in calls:
            continue
        try:
            packet = KnowledgeDelivery.model_validate_json(message.text)
        except ValidationError:
            try:
                packet = KnowledgeContext.model_validate_json(message.text)
            except ValidationError:
                continue
        tasks[message.tool_call_id] = packet.model_dump(mode="json", by_alias=True)
    return {"tasks": tasks, "answer": final.text, "source_message_id": final.id}


def _outputs(value: Any) -> dict[str, Any]:
    raw = value.outputs if hasattr(value, "outputs") else value.get("outputs", {})
    return raw or {}


def _score(value: bool, comment: str) -> dict[str, Any]:
    return {"score": int(value), "comment": comment}


def answer_correctness(run: Any, example: Any) -> dict[str, Any]:
    actual = _outputs(run)
    expected = _outputs(example)
    required = expected.get("required_answer_terms", ())
    return _score(
        all(term in actual.get("answer", "") for term in required), "required terms"
    )


def answer_relevance(run: Any, example: Any) -> dict[str, Any]:
    """Lexical fixture proxy only; a real semantic judgement requires a versioned judge."""
    actual = _outputs(run)
    expected = _outputs(example)
    terms = expected.get("topic_terms", ())
    return _score(
        all(term in actual.get("answer", "") for term in terms), "fixture topic terms"
    )


def context_delivery(run: Any, example: Any) -> dict[str, Any]:
    """Measure only evidence actually carried by a parent task message."""
    expected = _outputs(example)
    packets = tuple(
        packet for packet in _outputs(run).get("tasks", {}).values()
        if packet.get("outcome", packet.get("status")) in {"complete", "verified", "partial"}
    )
    if expected.get("unsupported"):
        return _score(not packets, "unsupported evidence withheld")

    def location_matches(required: dict[str, Any], observed: dict[str, Any]) -> bool:
        return all(observed.get(key) == value for key, value in required.items())

    def matches(required: dict[str, Any], packet: dict[str, Any]) -> bool:
        for citation in packet.get("citations", ()):
            if packet.get("kind") == "knowledge_delivery":
                if any(location_matches(required["location"], loc) for loc in citation["locations"]) and all(
                    term in (citation.get("quote") or "") for term in required.get("excerpt_terms", ())
                ):
                    return True
                continue
            if not location_matches(required["location"], citation["location"]):
                continue
            if required.get("visual") and not any(
                visual["canonicalRevisionId"] == citation["canonicalRevisionId"]
                and location_matches(required["location"], visual["location"])
                for visual in packet.get("visuals", ())
            ):
                continue
            excerpt = " ".join(
                quote["text"] for quote in packet.get("quotes", ()) if quote["locator"] == citation
            )
            if all(term in excerpt for term in required.get("excerpt_terms", ())):
                return True
        return False

    anchors = expected.get("required_evidence", ())
    return _score(
        bool(anchors) and all(any(matches(anchor, packet) for packet in packets) for anchor in anchors),
        "typed source locations and evidence delivered to parent",
    )
