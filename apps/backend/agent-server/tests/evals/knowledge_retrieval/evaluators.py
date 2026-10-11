"""Single-metric offline evaluators for observed task/answer outputs."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import ToolMessage
from app.agent.params.middleware.knowledge_citations.contract import VERIFIED_SOURCES_ARTIFACT_KEY

_CITE = re.compile(r"\[([0-9a-f]{64}:[A-Za-z0-9_-]+)\]")


def extract_observed_agent_output(state: dict[str, Any]) -> dict[str, Any]:
    """Extract the verified task ToolMessage and same-message citation data."""
    final = state["messages"][-1]
    tasks = {message.tool_call_id: json.loads(str(message.content))
             for message in state.get("messages", ())
             if isinstance(message, ToolMessage) and isinstance(message.artifact, dict)
             and VERIFIED_SOURCES_ARTIFACT_KEY in message.artifact}
    data = [item for item in state.get("ui", ()) if item.get("name") == "source_presentation"
            and item.get("props", {}).get("sourceMessageId") == final.id]
    return {"tasks": tasks, "answer": final.text, "source_message_id": final.id,
            "sources": data[-1]["props"] if data else None}


def _outputs(value: Any) -> dict[str, Any]:
    raw = value.outputs if hasattr(value, "outputs") else value.get("outputs", {})
    return raw or {}


def _score(value: bool, comment: str) -> dict[str, Any]:
    return {"score": int(value), "comment": comment}


def answer_correctness(run: Any, example: Any) -> dict[str, Any]:
    actual = _outputs(run)
    expected = _outputs(example)
    required = expected.get("required_answer_terms", ())
    return _score(all(term in actual.get("answer", "") for term in required), "required terms")


def answer_relevance(run: Any, example: Any) -> dict[str, Any]:
    """Lexical fixture proxy only; a real semantic judgement requires a versioned judge."""
    actual = _outputs(run)
    expected = _outputs(example)
    terms = expected.get("topic_terms", ())
    return _score(all(term in actual.get("answer", "") for term in terms), "fixture topic terms")


def groundedness(run: Any, _example: Any) -> dict[str, Any]:
    actual = _outputs(run)
    tasks = actual.get("tasks", {})
    answer_cites = set(_CITE.findall(actual.get("answer", "")))
    data = actual.get("sources") or {}
    records = data.get("sources", ())
    data_ids = {item.get("sourceId") for item in records}
    def matches_task(item):
        task = tasks.get(item.get("taskToolCallId"), {})
        return task.get("outcome") == "answered" and any(
            source["source_id"] == item.get("sourceId")
            and source["snapshot_id"] == item.get("snapshotId")
            and source["search_tool_call_id"] == item.get("searchToolCallId")
            for source in task.get("sources", ())
        )
    ok = (bool(answer_cites) and answer_cites == data_ids
          and data.get("sourceMessageId") == actual.get("source_message_id")
          and all(matches_task(item) for item in records))
    return _score(ok, "task/answer/UI source identity and provenance agreement")


def retrieval_relevance(run: Any, example: Any) -> dict[str, Any]:
    actual = _outputs(run)
    expected = _outputs(example)
    keys = {item.get("evidence_key") for task in actual.get("tasks", {}).values() for item in task.get("sources", ())}
    relevant = set(expected.get("relevant_evidence_keys", ()))
    return _score(bool(relevant) and bool(keys.intersection(relevant)), "gold evidence hit")
