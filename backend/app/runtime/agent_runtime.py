from __future__ import annotations

import ast
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import BaseModel, Field

from app.runtime.config import SETTINGS
from app.runtime.model_factory import build_chat_model, build_model_middleware

_MCP_CLIENT_CONTROL_KEYS = {
    "enabled",
    "retries",
    "timeout_seconds",
    "backoff_seconds",
    "tool",
    "tool_args",
    "default_args",
}
_STRUCTURED_OUTPUT_TOOL_NAMES = {"AgentStructuredResponse"}
_MODEL_IDENTITY_PATTERN = re.compile(
    r"(你.*(什么|哪个|哪一个).*模型|你是.*模型|底层模型|当前.*模型|使用.*模型|用的.*模型)"
)


@dataclass(slots=True)
class AgentToolCall:
    tool_call_id: str
    tool_name: str
    tool_source: str = "mcp_remote"
    input_digest: str = ""
    output_digest: str = ""
    status: str = "success"


@dataclass(slots=True)
class AgentExecutionResult:
    final_answer: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[AgentToolCall] = field(default_factory=list)
    raw_messages: list[Any] = field(default_factory=list)


class AgentCitation(BaseModel):
    citation_id: str = Field(default="")
    source_type: str = Field(default="mcp_tool")
    source_ref: str = Field(default="")
    snippet: str = Field(default="")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class AgentStructuredResponse(BaseModel):
    final_answer: str = Field(description="面向用户的最终答案")
    citations: list[AgentCitation] = Field(default_factory=list, description="答案引用来源")


def build_mcp_client_servers(mcp_servers: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    client_servers: dict[str, dict[str, Any]] = {}
    for name, raw in mcp_servers.items():
        if not isinstance(raw, dict):
            continue
        if not bool(raw.get("enabled", True)):
            continue
        client_servers[name] = {
            key: value
            for key, value in raw.items()
            if key not in _MCP_CLIENT_CONTROL_KEYS and value is not None
        }
    return client_servers


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
            elif item is not None:
                parts.append(str(item))
        return "\n".join(parts)
    if content is None:
        return ""
    return str(content)


def _parse_json_like(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text or text[0] not in "[{":
        return value
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    try:
        return ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return value


def _unwrap_tool_payload(value: Any) -> Any:
    parsed = _parse_json_like(value)
    if isinstance(parsed, dict) and "content" in parsed:
        return _unwrap_tool_payload(parsed.get("content"))
    if isinstance(parsed, list):
        for item in parsed:
            if not isinstance(item, dict):
                continue
            text = item.get("text")
            if isinstance(text, str):
                unwrapped = _unwrap_tool_payload(text)
                if unwrapped is not text:
                    return unwrapped
    return parsed


def _extract_citations_from_payload(
    *,
    tool_name: str,
    tool_call_id: str,
    payload: Any,
) -> list[dict[str, Any]]:
    data = _unwrap_tool_payload(payload)
    candidates: Any = None
    if isinstance(data, dict):
        candidates = (
            data.get("items") or data.get("results") or data.get("data") or data.get("documents")
        )
    elif isinstance(data, list):
        candidates = data

    if not isinstance(candidates, list):
        return []

    citations: list[dict[str, Any]] = []
    for index, item in enumerate(candidates, start=1):
        if not isinstance(item, dict):
            continue
        source_ref = str(item.get("source_ref") or item.get("url") or "").strip()
        snippet = str(
            item.get("snippet")
            or item.get("content")
            or item.get("raw_content")
            or item.get("summary")
            or ""
        ).strip()
        if not source_ref and not snippet:
            continue
        citations.append(
            {
                "citation_id": f"ct_{tool_call_id}_{index}",
                "source_type": tool_name,
                "source_ref": source_ref or f"tool://{tool_name}/{index}",
                "snippet": snippet,
                "confidence": 0.8,
            }
        )
    return citations


def _extract_tool_calls(messages: list[Any]) -> list[AgentToolCall]:
    pending: dict[str, AgentToolCall] = {}
    ordered: list[AgentToolCall] = []

    for message in messages:
        for call in getattr(message, "tool_calls", None) or []:
            if not isinstance(call, dict):
                continue
            call_id = str(call.get("id") or f"tool_call_{len(ordered) + 1}")
            tool_name = str(call.get("name") or "unknown_tool")
            if tool_name in _STRUCTURED_OUTPUT_TOOL_NAMES:
                continue
            args = call.get("args", {})
            record = AgentToolCall(
                tool_call_id=call_id,
                tool_name=tool_name,
                input_digest=json.dumps(args, ensure_ascii=False, default=str)[:500],
                status="initiated",
            )
            pending[call_id] = record
            ordered.append(record)

        message_type = getattr(message, "type", "")
        tool_call_id = str(getattr(message, "tool_call_id", "") or "")
        if message_type != "tool" or not tool_call_id:
            continue

        record = pending.get(tool_call_id)
        if record is None:
            tool_name = str(getattr(message, "name", "") or "unknown_tool")
            if tool_name in _STRUCTURED_OUTPUT_TOOL_NAMES:
                continue
            record = AgentToolCall(tool_call_id=tool_call_id, tool_name=tool_name)
            pending[tool_call_id] = record
            ordered.append(record)

        content_text = _content_to_text(getattr(message, "content", ""))
        status = str(getattr(message, "status", "") or "success")
        record.output_digest = content_text[:500]
        record.status = "error" if status == "error" else "success"

    return ordered


def _extract_citations(messages: list[Any]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    for message in messages:
        if getattr(message, "type", "") != "tool":
            continue
        tool_call_id = str(getattr(message, "tool_call_id", "") or "tool_call")
        tool_name = str(getattr(message, "name", "") or "mcp_tool")
        if tool_name in _STRUCTURED_OUTPUT_TOOL_NAMES:
            continue
        payloads = [getattr(message, "content", "")]
        artifact = getattr(message, "artifact", None)
        if artifact is not None:
            payloads.append(artifact)
        for payload in payloads:
            citations.extend(
                _extract_citations_from_payload(
                    tool_name=tool_name,
                    tool_call_id=tool_call_id,
                    payload=payload,
                )
            )
    return citations


def _latest_user_text(messages: list[dict[str, str]]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


def _is_model_identity_question(messages: list[dict[str, str]]) -> bool:
    return bool(_MODEL_IDENTITY_PATTERN.search(_latest_user_text(messages)))


def _model_identity_answer(model: str) -> str:
    return (
        f"当前后端配置的模型是 `{model}`。"
        "我是 OpenDesign 工程助手；模型身份以服务端 DEFAULT_MODEL 配置为准。"
    )


class AgentRuntime:
    async def execute(
        self,
        *,
        model: str,
        mcp_servers: dict[str, dict[str, Any]],
        messages: list[dict[str, str]],
        thread_id: str,
    ) -> AgentExecutionResult:
        if model.strip().lower().startswith("mock:"):
            user_text = "\n\n".join(
                item["content"] for item in messages if item.get("role") == "user"
            )
            return AgentExecutionResult(final_answer=user_text)
        if _is_model_identity_question(messages):
            return AgentExecutionResult(final_answer=_model_identity_answer(model))

        client_servers = build_mcp_client_servers(mcp_servers)
        client = MultiServerMCPClient(client_servers) if client_servers else None
        tools = await client.get_tools() if client is not None else []
        model_policy = dict(SETTINGS.model_policy)
        model_policy["default_model"] = model

        agent = create_agent(
            model=build_chat_model(model, model_policy),
            tools=tools,
            system_prompt=(
                f"你是 OpenDesign 工程助手，当前后端配置模型是 {model}。"
                "当用户询问你是什么模型、底层模型或当前使用模型时，"
                "必须按该配置回答，不要自称其他模型。"
                "只有在用户需要外部实时信息、检索资料或调用系统能力时，"
                "才从可用 MCP 工具中自主选择合适工具；不要为了普通问答或身份问题调用工具。"
                "不要编造工具没有返回的来源。"
            ),
            middleware=build_model_middleware(
                model_policy=model_policy,
                retry_policy=SETTINGS.model_retry_policy,
                fallback_enabled=SETTINGS.model_auto_fallback,
            ),
            response_format=AgentStructuredResponse
            if SETTINGS.structured_output_enabled
            else None,
        )
        recursion_limit = int(os.getenv("AGENT_RECURSION_LIMIT", "12"))
        result = await agent.ainvoke(
            {"messages": messages},
            config={"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit},
        )
        raw_messages = list(result.get("messages", [])) if isinstance(result, dict) else []
        structured_response = (
            result.get("structured_response") if isinstance(result, dict) else None
        )
        extracted_citations = _extract_citations(raw_messages)
        if isinstance(structured_response, AgentStructuredResponse):
            structured_citations = [
                citation.model_dump() for citation in structured_response.citations
            ]
            final_answer = structured_response.final_answer
            citations = structured_citations or extracted_citations
        else:
            final_answer = (
                _content_to_text(getattr(raw_messages[-1], "content", "")) if raw_messages else ""
            )
            citations = extracted_citations
        return AgentExecutionResult(
            final_answer=final_answer,
            citations=citations,
            tool_calls=_extract_tool_calls(raw_messages),
            raw_messages=raw_messages,
        )


AGENT_RUNTIME = AgentRuntime()
