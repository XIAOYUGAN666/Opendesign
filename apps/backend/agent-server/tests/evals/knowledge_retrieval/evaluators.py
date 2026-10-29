"""Single-metric offline evaluators for observed task/answer outputs."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import ToolMessage


def extract_observed_agent_output(state: dict[str, Any]) -> dict[str, Any]:
    """Observe actual task text. This is not a source-verification score."""
    final = state["messages"][-1]
    tasks = {
        message.tool_call_id: message.text
        for message in state.get("messages", ())
        if isinstance(message, ToolMessage) and message.name == "task"
    }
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
