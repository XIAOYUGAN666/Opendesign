"""Single-metric offline evaluators for observed task/answer outputs."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import ToolMessage

_CITE = re.compile(r"\[E([1-9][0-9]*)\]")


def extract_observed_agent_output(state: dict[str, Any]) -> dict[str, Any]:
    """Extract the verified task ToolMessage and same-message citation data."""
    tasks = [
        message for message in state.get("messages", ())
        if isinstance(message, ToolMessage) and message.name == "task"
    ]
    if len(tasks) != 1:
        raise ValueError("expected one task ToolMessage")
    task = json.loads(str(tasks[0].content))
    data = [item for item in state.get("ui", ()) if item.get("name") == "knowledge_citations"]
    return {
        "task": task,
        "answer": str(state["messages"][-1].content),
        "citations": data[-1]["props"] if data else None,
    }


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
    task = actual.get("task", {})
    cited = set(task.get("cited_evidence_ids", ()))
    answer_cites = {f"E{index}" for index in _CITE.findall(actual.get("answer", ""))}
    data = actual.get("citations") or {}
    data_ids = {item.get("evidenceId") for item in data.get("citations", ())}
    ok = (
        task.get("status") in {"success", "partial"}
        and bool(cited)
        and answer_cites == cited == data_ids
        and len(data.get("citations", ())) == len(task.get("evidence", ())) == len(cited)
        and task.get("snapshot_id") == data.get("snapshotId")
    )
    return _score(ok, "task/answer/UI citation and snapshot agreement")


def retrieval_relevance(run: Any, example: Any) -> dict[str, Any]:
    actual = _outputs(run)
    expected = _outputs(example)
    keys = {item.get("evidence_key") for item in actual.get("task", {}).get("evidence", ())}
    relevant = set(expected.get("relevant_evidence_keys", ()))
    return _score(bool(relevant) and bool(keys.intersection(relevant)), "gold evidence hit")
