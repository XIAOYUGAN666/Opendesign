from __future__ import annotations

import logging
import asyncio
import json

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.agents.middleware.types import ModelResponse
from langchain.agents.structured_output import StructuredOutputValidationError
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from openai import APIError
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.finalize import finalize_delivery
from app.agent.params.subagents.knowledge_researcher.retrieval.models import location_labels
from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceGap, KnowledgeDelivery
from app.agent.params.subagents.knowledge_researcher.state import InvestigationState, ResearchRun

_SAFE_FAILURE = "知识库检索暂不可用，请稍后重试。"
_REPAIR_DRAFT = (
    "根据已取得的原文证据提交结构化结果。每项 claim 用一句话，少于 200 字，"
    "适用条件放入 conditions，出处使用已有 evidence_ids。缺少证据的事项列入 gaps。"
)
_LOGGER = logging.getLogger(__name__)


def _model_read_messages(messages):
    """Describe each verified source once across the current model request."""
    def project(chunk, seen):
        identifier = chunk.get("evidence_id")
        if not identifier:
            return chunk
        if identifier in seen:
            return {"evidence_id": identifier}
        seen.add(identifier)
        view = {key: value for key, value in chunk.items()
                if key not in {"locators", "visualTargets", "visuals", "sourceLocations"}}
        return view | {"sourceLocations": location_labels(chunk.get("sourceLocations", []))}

    projected = []
    seen = set()
    for message in messages:
        if (isinstance(message, ToolMessage) and message.name in {"read_evidence", "read_visual"}
                and isinstance(message.content, str)):
            try:
                payload = json.loads(message.content)
            except ValueError:
                payload = None
            if isinstance(payload, dict) and isinstance(payload.get("items"), list):
                for item in payload["items"]:
                    if "primary" in item:
                        item.pop("original_media", None)
                        item["primary"] = project(item["primary"], seen)
                        item["neighbors"] = [project(chunk, seen) for chunk in item.get("neighbors", ())]
                message = message.model_copy(update={"content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))})
        projected.append(message)
    return projected


def _safe_model_error_category(error: Exception) -> str:
    name = type(error).__name__
    if name in {"BadRequestError", "UnprocessableEntityError"}:
        return "provider_request_rejected"
    if name in {"APITimeoutError", "APIConnectionError"}:
        return "provider_unavailable"
    if name in {"ValidationError", "ValueError", "TypeError"}:
        return "model_contract_error"
    return "model_invocation_error"


def _sanitize_child_model_response(response):
    """Drop reasoning/encrypted blocks before LangGraph streams or checkpoints."""
    if isinstance(response, AIMessage):
        messages = [response]
        structured = None
        direct = True
    elif isinstance(response, ModelResponse):
        messages = response.result
        structured = response.structured_response
        direct = False
    else:
        return AIMessage(content=_SAFE_FAILURE)
    cleaned = []
    for message in messages:
        if isinstance(message, ToolMessage):
            if len(str(message.content)) > 12_000 or message.artifact is not None:
                return AIMessage(content=_SAFE_FAILURE)
            cleaned.append(message)
            continue
        if not isinstance(message, AIMessage):
            return AIMessage(content=_SAFE_FAILURE)
        if structured is not None and not message.tool_calls:
            text = ""
        elif isinstance(message.content, str):
            text = message.content
        elif isinstance(message.content, list):
            text = "\n".join(
                block["text"]
                for block in message.content
                if isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            )
        else:
            text = ""
        if len(text) > 12_000 or len(str(message.tool_calls)) > 32_000:
            return AIMessage(content=_SAFE_FAILURE)
        cleaned.append(
            message.model_copy(
                update={
                    "content": text,
                    "additional_kwargs": {},
                }
            )
        )
    return (
        cleaned[0]
        if direct
        else ModelResponse(result=cleaned, structured_response=structured)
    )


class InvestigationMiddleware(AgentMiddleware[InvestigationState, ResearchRun]):
    state_schema = InvestigationState

    def __init__(self, alternatives=()):
        self.alternatives = alternatives

    @hook_config(can_jump_to=["end"])
    async def abefore_model(self, state, runtime):
        run = runtime.context
        if reason := run.exhausted():
            run.stop_reason = reason
            return {"jump_to": "end"}
        return None

    async def awrap_model_call(self, request, handler):
        run = request.runtime.context
        for model in (request.model, *self.alternatives):
            if reason := run.exhausted():
                run.stop_reason = reason
                break
            run.rounds += 1
            try:
                async with asyncio.timeout_at(run.deadline):
                    current = request.override(model=model, messages=_model_read_messages(request.messages))
                    try:
                        with run.measure("model"):
                            response = await handler(current)
                    except StructuredOutputValidationError as error:
                        run.tokens += (error.ai_message.usage_metadata or {}).get("total_tokens", 0)
                        if reason := run.exhausted():
                            run.stop_reason = reason
                            break
                        run.rounds += 1
                        retry = current.override(
                            messages=[*current.messages, HumanMessage(content=_REPAIR_DRAFT)],
                            tools=[],
                        )
                        with run.measure("model"):
                            response = await handler(retry)
                messages = response.result if isinstance(response, ModelResponse) else [response]
                for message in messages:
                    if isinstance(message, AIMessage):
                        run.tokens += (message.usage_metadata or {}).get("total_tokens", 0)
                return response
            except TimeoutError:
                run.stop_reason = "investigation_timeout"
                break
            except StructuredOutputValidationError as error:
                run.tokens += (error.ai_message.usage_metadata or {}).get("total_tokens", 0)
                run.stop_reason = "model_contract_error"
                _LOGGER.warning("knowledge evidence draft remained invalid after correction")
                break
            except (APIError, ValidationError, ConnectionError, ValueError, RuntimeError) as error:
                _LOGGER.warning("knowledge model call failed category=%s", _safe_model_error_category(error))
        run.stop_reason = run.stop_reason or "model_unavailable"
        return AIMessage(content="")

    async def awrap_tool_call(self, request, handler):
        run = request.runtime.context
        reason = run.exhausted()
        if reason and reason != "round_limit":
            run.stop_reason = reason
            return ToolMessage(content=reason, tool_call_id=request.tool_call["id"])
        try:
            async with asyncio.timeout_at(run.deadline):
                return await handler(request)
        except TimeoutError:
            run.stop_reason = "investigation_timeout"
            return ToolMessage(content=run.stop_reason, tool_call_id=request.tool_call["id"])
        except KnowledgeSearchClientError as error:
            if error.code in {"research_context_stale", "research_context_expired"}:
                await run.refresh()
                content = "来源版本已变化。请重新检索当前事项并回读新锚点。"
            else:
                content = error.code
            return ToolMessage(content=content, tool_call_id=request.tool_call["id"])

    async def aafter_agent(self, state, runtime):
        run = runtime.context
        try:
            with run.measure("finalize"):
                async with asyncio.timeout(run.limits.finalization_seconds):
                    delivery = await finalize_delivery(state, run, runtime.store)
        except (TimeoutError, KnowledgeSearchClientError):
            delivery = KnowledgeDelivery(
                outcome="failed", stop_reason="finalization_unavailable",
                gaps=(EvidenceGap(item_id="task", reason="service_failure", missing="当前发布证据无法完成最终校验。"),),
            )
        if delivery.items:
            text = "\n".join(item.claim for item in delivery.items)
        elif delivery.outcome == "failed" or delivery.stop_reason == "model_unavailable":
            text = _SAFE_FAILURE
        else:
            text = "当前研究未取得足以交付的可核验证据。"
        return {"structured_response": delivery.model_dump(mode="json", by_alias=True), "messages": [AIMessage(content=text)]}
