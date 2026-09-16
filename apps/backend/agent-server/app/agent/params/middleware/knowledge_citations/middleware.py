from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Annotated

from langchain.agents.middleware import AgentMiddleware, AgentState
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from pydantic import ValidationError

from app.agent.params.middleware.knowledge_citations.contract import (
    KnowledgeCitationsV1,
    KnowledgeCitationV1,
)
from app.agent.params.subagents.knowledge_researcher.page_claims import (
    citation_page_claims_match,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchResult,
)


class KnowledgeCitationsState(AgentState):
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]


_CITATION_RE = re.compile(r"\[E[1-9][0-9]*\]")
_SAFE_FAILURE = "无法验证知识库引用，暂不提供结论。"


def _current_turn(messages: Sequence[object]) -> Sequence[object]:
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            return messages[index + 1 :]
    return ()


def _knowledge_task_ids(message: object) -> tuple[str, ...]:
    if not isinstance(message, AIMessage):
        return ()
    matched: list[str] = []
    for call in message.tool_calls:
        if call.get("name") != "task":
            continue
        args = call.get("args")
        if (
            not isinstance(args, Mapping)
            or args.get("subagent_type") != "knowledge-researcher"
        ):
            continue
        identifier = call.get("id")
        if not isinstance(identifier, str) or not identifier or len(identifier) > 512:
            matched.append("")
        else:
            matched.append(identifier)
    return tuple(matched)


def _safe_final(final: AIMessage) -> AIMessage:
    return final.model_copy(update={"content": _SAFE_FAILURE})


class KnowledgeCitationsMiddleware(AgentMiddleware[KnowledgeCitationsState, object]):
    state_schema = KnowledgeCitationsState

    def after_agent(self, state, runtime):
        del runtime
        messages = state.get("messages") or ()
        if not isinstance(messages, Sequence):
            return None
        current = _current_turn(messages)
        if (
            not current
            or not isinstance(current[-1], AIMessage)
            or current[-1].tool_calls
        ):
            return None
        final = current[-1]
        final_text = final.text
        tasks = [id_ for message in current for id_ in _knowledge_task_ids(message)]
        if not tasks:
            return None
        if (
            len(tasks) != 1
            or not tasks[0]
            or not isinstance(final_text, str)
            or not final.id
        ):
            return {"messages": [_safe_final(final)]}
        task_id = tasks[0]
        responses = [
            message
            for message in current
            if isinstance(message, ToolMessage) and message.tool_call_id == task_id
        ]
        if len(responses) != 1 or not isinstance(responses[0].content, str):
            return {"messages": [_safe_final(final)]}
        try:
            result = KnowledgeResearchResult.model_validate_json(responses[0].content)
        except ValidationError:
            return {"messages": [_safe_final(final)]}
        if (
            result.status not in {"success", "partial", "no_evidence"}
            or result.snapshot_id is None
            or len(result.cited_evidence_ids) != len(result.evidence)
            or len(set(result.cited_evidence_ids)) != len(result.cited_evidence_ids)
            or (result.status in {"success", "partial"} and not result.evidence)
            or (result.status == "no_evidence" and result.evidence)
        ):
            return {"messages": [_safe_final(final)]}
        ledger = dict(zip(result.cited_evidence_ids, result.evidence, strict=True))
        found = tuple(
            dict.fromkeys(item[1:-1] for item in _CITATION_RE.findall(final_text))
        )
        if any(item not in ledger for item in found):
            return {"messages": [_safe_final(final)]}
        if not citation_page_claims_match(final_text, ledger):
            return {"messages": [_safe_final(final)]}
        if result.status in {"success", "partial"} and not found:
            return {"messages": [_safe_final(final)]}
        if result.status == "no_evidence":
            return {
                "messages": [
                    final.model_copy(
                        update={
                            "content": "知识库中未找到可引用的证据，无法给出可靠结论。"
                        }
                    )
                ]
            }
        citations = tuple(
            KnowledgeCitationV1(
                evidence_id=evidence_id,
                knowledge_base_id=ledger[evidence_id].knowledge_base_id,
                knowledge_base_name=ledger[evidence_id].knowledge_base_name,
                document_id=ledger[evidence_id].document_id,
                document_name=ledger[evidence_id].document_name,
                version_id=ledger[evidence_id].version_id,
                point_id=ledger[evidence_id].point_id,
                point_kind=ledger[evidence_id].point_kind,
                page_index=ledger[evidence_id].page_index,
                page_range=ledger[evidence_id].page_range,
                excerpt=ledger[evidence_id].excerpt,
                retrieval_branches=ledger[evidence_id].retrieval_branches,
                has_visual=ledger[evidence_id].has_visual,
            )
            for evidence_id in found
        )
        payload = KnowledgeCitationsV1(
            task_tool_call_id=task_id,
            snapshot_id=result.snapshot_id,
            citations=citations,
        )
        push_ui_message(
            "knowledge_citations",
            payload.model_dump(by_alias=True, mode="json"),
            id=f"knowledge-citations:{final.id}:{task_id}",
            message=final,
            state_key="ui",
        )
        return None
