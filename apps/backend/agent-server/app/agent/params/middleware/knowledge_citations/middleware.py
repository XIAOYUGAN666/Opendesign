from __future__ import annotations

import re
from dataclasses import replace
from collections.abc import Mapping, Sequence
from typing import Annotated
from uuid import uuid4

from langchain.agents.middleware import AgentMiddleware, AgentState, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from langgraph.types import Command
from pydantic import ValidationError

from app.agent.params.middleware.knowledge_citations.contract import (
    SourcePresentation, ValidatedSource, VERIFIED_SOURCES_ARTIFACT_KEY,
)
from app.agent.params.middleware.runtime.model import invoke_without_streaming
from app.agent.params.subagents.knowledge_researcher.page_claims import citation_page_claims_match
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeResearchResult
from app.agent.params.subagents.knowledge_researcher.visuals import private_visual_session


class KnowledgeCitationsState(AgentState):
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]


_CITATION_RE = re.compile(r"\[([0-9a-f]{64}:[A-Za-z0-9_-]+)\]")
_SAFE_FAILURE = "无法验证知识库引用，暂不提供结论。"


def _current_turn(messages: Sequence[object]) -> Sequence[object]:
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            return messages[index + 1:]
    return ()


class KnowledgeCitationsMiddleware(AgentMiddleware[KnowledgeCitationsState, object]):
    state_schema = KnowledgeCitationsState

    def __init__(self, *, knowledge_subagent_name: str | None = None):
        self.knowledge_subagent_name = knowledge_subagent_name

    def _is_knowledge_call(self, call) -> bool:
        args = call.get("args")
        return (self.knowledge_subagent_name is not None and call.get("name") == "task"
                and isinstance(args, Mapping) and args.get("subagent_type") == self.knowledge_subagent_name)

    async def awrap_tool_call(self, request, handler):
        # Trust comes from this registered handler invocation, not JSON shape.
        if self._is_knowledge_call(request.tool_call):
            with private_visual_session():
                returned = await handler(request)
        else:
            returned = await handler(request)
        update = returned.update if isinstance(returned, Command) else None
        messages = update.get("messages", ()) if isinstance(update, Mapping) else [returned]
        if not self._is_knowledge_call(request.tool_call):
            cleaned = []
            for message in messages:
                if (isinstance(message, ToolMessage) and isinstance(message.artifact, Mapping)
                        and VERIFIED_SOURCES_ARTIFACT_KEY in message.artifact):
                    artifact = {key: value for key, value in message.artifact.items() if key != VERIFIED_SOURCES_ARTIFACT_KEY}
                    message = message.model_copy(update={"artifact": artifact})
                cleaned.append(message)
            if isinstance(returned, Command) and isinstance(update, Mapping) and "messages" in update:
                return replace(returned, update={**update, "messages": cleaned})
            return cleaned[0] if cleaned else returned
        matching = [message for message in messages if isinstance(message, ToolMessage)
                    and message.tool_call_id == request.tool_call["id"]]
        if len(matching) != 1:
            raise ValueError("registered knowledge task returned unexpected message identity")
        message = matching[0]
        result = KnowledgeResearchResult.model_validate_json(message.content)
        sources = [ValidatedSource(**item.model_dump(), task_tool_call_id=message.tool_call_id).model_dump(mode="json")
                   for item in result.sources]
        artifact = dict(message.artifact) if isinstance(message.artifact, Mapping) else {}
        artifact[VERIFIED_SOURCES_ARTIFACT_KEY] = sources
        validated = message.model_copy(update={"artifact": artifact,
            "status": "error" if result.outcome == "failed" else "success"})
        if isinstance(returned, Command):
            return replace(returned, update={**update, "messages": [validated if item is message else item for item in messages]})
        return validated

    async def awrap_model_call(self, request, handler) -> ModelResponse:
        current = _current_turn(request.messages)
        tasks = [message for message in current if isinstance(message, ToolMessage)
                 and isinstance(message.artifact, Mapping)
                 and VERIFIED_SOURCES_ARTIFACT_KEY in message.artifact]
        delegated = any(isinstance(message, AIMessage) and any(self._is_knowledge_call(call) for call in message.tool_calls)
                        for message in current)
        if not tasks and not delegated:
            return await handler(request)
        response = await invoke_without_streaming(request, handler)
        entries = []
        ledger = {}
        valid_sources = True
        try:
            for task in tasks:
                for raw in task.artifact[VERIFIED_SOURCES_ARTIFACT_KEY]:
                    item = ValidatedSource.model_validate(raw)
                    if item.task_tool_call_id != task.tool_call_id:
                        raise ValueError("source task association mismatch")
                    prior = ledger.get(item.source_id)
                    exclude = {"task_tool_call_id", "search_tool_call_id", "retrieval_branches", "mime_type"}
                    if prior is not None and prior.model_dump(exclude=exclude) != item.model_dump(exclude=exclude):
                        raise ValueError("conflicting sources")
                    ledger.setdefault(item.source_id, item)
                    entries.append(item)
        except (ValidationError, ValueError, TypeError):
            valid_sources = False
        result = []
        for message in response.result:
            if not isinstance(message, AIMessage) or message.tool_calls:
                result.append(message)
                continue
            final = message.model_copy(update={"id": message.id or str(uuid4())})
            cited = tuple(dict.fromkeys(_CITATION_RE.findall(final.text)))
            if (not valid_sources or not tasks or any(key not in ledger for key in cited)
                    or not citation_page_claims_match(final.text, ledger)
                    or (ledger and not cited)):
                final = final.model_copy(update={"content": _SAFE_FAILURE, "additional_kwargs": {}})
                cited = ()
            elif not ledger:
                final = final.model_copy(update={"content": _SAFE_FAILURE if any(task.status == "error" for task in tasks)
                    else "知识库中未找到可引用的证据，无法给出可靠结论。", "additional_kwargs": {}})
            payload = SourcePresentation(source_message_id=final.id,
                sources=tuple(item for item in entries if item.source_id in cited))
            push_ui_message("sources", payload.model_dump(by_alias=True, mode="json"),
                id=f"sources:{final.id}", message=final, state_key="ui")
            result.append(final)
        return ModelResponse(result=result, structured_response=response.structured_response)
