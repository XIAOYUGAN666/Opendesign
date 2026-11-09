from __future__ import annotations

import logging

from langchain.agents.middleware import wrap_model_call
from langchain.agents.middleware.types import ModelResponse
from langchain_core.messages import AIMessage, ToolMessage
from openai import APIError

_SAFE_FAILURE = "知识库检索暂不可用，请稍后重试。"
_LOGGER = logging.getLogger(__name__)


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
        if isinstance(message.content, str):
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


@wrap_model_call
async def sanitize_research_model(request, handler):
    try:
        return _sanitize_child_model_response(await handler(request))
    except APIError as error:
        _LOGGER.warning("knowledge model call failed category=%s", _safe_model_error_category(error))
        return AIMessage(content=_SAFE_FAILURE)
