from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import struct
from typing import Annotated
from uuid import UUID
import inspect
import os
import zlib

from langchain_core.runnables import ensure_config
from src.agent.middleware.run_activity import RunSummaryRecord, SourceActivityRecord

from langchain.agents.middleware.todo import Todo
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, RemoveMessage, ToolMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from langgraph.types import interrupt


from tests.fixtures.tool_activity_cases import CASE_PROMPT, tool_ui_calls, tool_ui_results, tool_ui_displays

FULL_ANSWER = "OpenDesign deterministic streamed answer for chat verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."

_consumed_fault_inputs: set[str] = set()


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def _viewport_png() -> bytes:
    width = height = 32
    pixels = b"".join(
        b"\x00" + bytes((32, 160, 224)) * width for _ in range(height)
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(
            b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        )
        + _png_chunk(b"IDAT", zlib.compress(pixels))
        + _png_chunk(b"IEND", b"")
    )


_VIEWPORT_IMAGE = {
    "type": "image",
    "data": base64.b64encode(_viewport_png()).decode("ascii"),
    "mime_type": "image/png",
}
_IMAGE_DELIVERY_FAILURE = (
    "The selected model does not support images returned by tools; "
    "this image was not sent."
)


class ChainReplyModel(BaseChatModel):
    """Offline model emitting real LangChain chunks for the SDK streaming path."""

    reply_id: str
    chunks: list[str]
    delay_seconds: float = 1.5

    @property
    def _llm_type(self) -> str:
        return "chain-reply-fixture"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(
            message=AIMessage(id=self.reply_id, content="".join(self.chunks)),
        )])

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        for index, content in enumerate(self.chunks):
            if index:
                await asyncio.sleep(self.delay_seconds)
            yield ChatGenerationChunk(message=AIMessageChunk(id=self.reply_id, content=content))


async def _stream_reply(reply_id: str, chunks: list[str], delay_seconds: float = 1.5) -> AIMessage:
    # Let LangGraph select its native streaming callback and retain the model's
    # actual message ID, so v2 deltas and the checkpoint refer to the same reply.
    return await ChainReplyModel(
        reply_id=reply_id, chunks=chunks, delay_seconds=delay_seconds,
    ).ainvoke([])


class ChatState(MessagesState):
    fault_pending: bool
    todos: list[Todo]
    approval_decisions: dict[str, object]
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]


def _prompt(state: ChatState) -> str:
    return next(
        (
            str(message.content)
            for message in reversed(state["messages"])
            if message.type == "human"
        ),
        "",
    )


def _answer_id(state: ChatState, suffix: str) -> str:
    user = next(message for message in reversed(state["messages"]) if message.type == "human")
    return f"{user.id}:{suffix}"


def chain_prelude_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    return {"messages": [AIMessage(id="chain-prelude", content=[
        {"type": "reasoning", "reasoning": "先检查当前文档。"},
        {"type": "text", "text": "I'll check the current Rhino document state."},
    ])]}


async def activity_node(state: ChatState) -> dict[str, object]:
    prompt = _prompt(state)
    if CASE_PROMPT in prompt:
        return {"messages":[AIMessage(id="fixture-tool-activity-ai",content="",tool_calls=tool_ui_calls())]}
    media_preview = "验证 MCP 图片预览" in prompt
    media_delivery_error = "验证图片交付失败后继续" in prompt
    repeat_case = "验证工具活动 重复调用" in prompt
    if (
        "验证工具活动" not in prompt
        and "phase6 工具审批" not in prompt
        and "验证思维链" not in prompt
        and not media_preview
        and not media_delivery_error
    ):
        return {}
    if "验证思维链" in prompt:
        await asyncio.sleep(1.5)
    tool_names = (
        ["fixture_tool_1"]
        if "验证工具活动 原文错误" in prompt
        else ["fixture_capture_viewport"]
        if media_preview
        else ["fixture_capture_viewport", "fixture_followup"]
        if media_delivery_error
        else [
            "fixture_snapshot",
            "fixture_execute_javascript_in_tauri_webview_with_a_long_tool_title",
            "fixture_execute_javascript_in_tauri_webview_with_a_long_tool_title",
            "fixture_search",
        ]
        if repeat_case
        else [
            f"fixture_tool_{index}"
            for index in range(1, 2 if "phase6 工具审批" in prompt else 3)
        ]
    )
    tool_calls = [
        {
            "name": name,
            "args": {"index": index},
            "id": f"fixture-repeat-{index}" if repeat_case else name.replace("_", "-"),
            "type": "tool_call",
        }
        for index, name in enumerate(tool_names, 1)
    ]
    return {
        "messages": [
            AIMessage(id="fixture-tool-activity-ai", content="", tool_calls=tool_calls)
        ],
    }


def approval_node(state: ChatState) -> dict[str, object]:
    prompt = _prompt(state)
    if "phase6" not in prompt:
        return {}
    count = 1 if "工具审批" in prompt else (2 if "多项" in prompt else 1)
    actions = [
        {
            "tool_call_id": "fixture-tool-1"
            if "工具审批" in prompt
            else f"fixture-{index}",
            "action_hash": "a" * 64,
            "display": {
                "title": f"测试操作 {index}",
                "summary": "离线工作区内的测试操作",
                "detail": None,
            },
            "reason": "执行前需要你的决定。",
            "allowed_options": ["deny", "once"]
            if "无范围" in prompt
            else ["deny", "once", "thread"],
            "grant_descriptor": None
            if "无范围" in prompt
            else {
                "descriptor_hash": "b" * 64,
                "display": "仅相同操作",
            },
        }
        for index in range(1, count + 1)
    ]
    payload = {
        "action_requests": [{"name": "execute", "args": action} for action in actions],
        "review_configs": [
            {"action_name": "execute", "allowed_decisions": ["approve", "reject"]}
            for _ in actions
        ],
    }
    if "无效" in prompt:
        payload["schema_version"] = 99
    response = interrupt(payload)
    return {"approval_decisions": response}


async def answer_node(state: ChatState) -> dict[str, object]:
    """Emit deterministic fixture content used by the browser smoke suite."""

    global _consumed_fault_inputs
    user_text = " ".join(str(message.content) for message in state["messages"])
    if CASE_PROMPT in user_text:
        return {"messages":tool_ui_results(_fixture_run(state))}
    if "验证 MCP 图片预览" in user_text:
        tool_call = next(
            call
            for message in state["messages"]
            if isinstance(message, AIMessage)
            for call in message.tool_calls
            if call["name"] == "fixture_capture_viewport"
        )
        return {
            "messages": [
                ToolMessage(
                    content=[
                        {"type": "text", "text": "Viewport capture succeeded."},
                        _VIEWPORT_IMAGE,
                    ],
                    tool_call_id=tool_call["id"],
                    status="success",
                )
            ]
        }
    if "验证图片交付失败后继续" in user_text:
        calls = {
            call["name"]: call
            for message in state["messages"]
            if isinstance(message, AIMessage)
            for call in message.tool_calls
        }
        original_content = [
            {"type": "text", "text": "Viewport capture succeeded."},
            _VIEWPORT_IMAGE,
        ]
        artifact = {
            "kind": "media-delivery",
            "version": 1,
            "phase": "tool_media_delivery",
            "original_content": original_content,
            "original_artifact": {"source": "mcp", "id": "fixture-capture"},
            "failures": [
                {
                    "code": "unsupported_media",
                    "media_index": 1,
                    "safe_message": _IMAGE_DELIVERY_FAILURE,
                }
            ],
        }
        return {
            "messages": [
                ToolMessage(
                    content=[
                        {"type": "text", "text": "Viewport capture succeeded."},
                        {"type": "text", "text": _IMAGE_DELIVERY_FAILURE},
                    ],
                    tool_call_id=calls["fixture_capture_viewport"]["id"],
                    artifact=artifact,
                    status="error",
                ),
                ToolMessage(
                    content="Follow-up completed after image delivery failed.",
                    tool_call_id=calls["fixture_followup"]["id"],
                    status="success",
                ),
            ]
        }
    if "验证工具活动 原文错误" in user_text:
        from src.agent.tools.errors import tool_error_artifact, tool_error_message

        call = next(
            call
            for message in state["messages"]
            if isinstance(message, AIMessage)
            for call in message.tool_calls
            if call["name"] == "fixture_tool_1"
        )
        return {"messages": [tool_error_message(
            call,
            "mcpToolFailed",
            tool_error_artifact("mcp", "failed", (
                "Upstream rejected this call.\nSecond line: <vehicle>.",
                "API key: synthetic-ui-test",
            )),
        )]}
    if "验证工具活动" in user_text or "phase6 工具审批" in user_text or "验证思维链" in user_text:
        await asyncio.sleep(3 if "取消" in user_text or "闪光" in user_text else 1.2)
        tool_ai = next(
            message
            for message in state["messages"]
            if message.id == "fixture-tool-activity-ai"
        )
        denied = any(
            decision.get("type") == "reject"
            for decision in (state.get("approval_decisions") or {}).get("decisions", [])
            if isinstance(decision, dict)
        )
        return {
            "messages": [
                ToolMessage(
                    content="fixture denied" if denied else f"fixture result {index}",
                    tool_call_id=call["id"],
                    status="error" if denied else "success",
                )
                for index, call in enumerate(tool_ai.tool_calls, 1)
            ]
        }
    fault_key = user_text if "保留中断文本" in user_text else None
    fault_pending = fault_key is not None and fault_key not in _consumed_fault_inputs
    if fault_key is not None:
        _consumed_fault_inputs.add(fault_key)

    await asyncio.sleep(0.08)
    update: dict[str, object] = {
        "messages": [AIMessage(id=_answer_id(state, "workbench-answer"), content=FULL_ANSWER[:5])],
        "fault_pending": fault_pending,
    }
    if "验证任务列表" in user_text:
        todos: list[Todo] = [
            {"content": "读取模型", "status": "completed"},
            {"content": "检查荷载组合", "status": "in_progress"},
            {"content": "复核结果", "status": "pending"},
        ]
        if "长任务列表" in user_text:
            todos.extend(
                {"content": f"复核步骤 {index}", "status": "pending"}
                for index in range(1, 41)
            )
        update["todos"] = todos
    return update


async def complete_node(state: ChatState) -> dict[str, object]:
    """Emit the final answer after a checkpointable streaming interval."""

    user_text = " ".join(str(message.content) for message in state["messages"])
    if "验收真实 Responses 思考" in _prompt(state):
        if os.getenv("RUN_RESPONSES_REASONING_E2E") != "1":
            raise RuntimeError("Live Responses browser fixture requires explicit opt-in")
        from src.agent.models.factory import create_model
        from src.agent.models.environment import load_model_environment
        model_id = "openai:gpt-6-luna" if "openai" in _prompt(state) else "deepseek:deepseek-flash"
        model = create_model(model_id, load_model_environment())
        model = model.bind(reasoning={"effort": "high", "summary": "detailed"}) if model_id.startswith("openai:") else model.bind(reasoning_effort="high")
        answer = await model.ainvoke([HumanMessage(content=(
            "Find and verify the shortest Hamiltonian tour starting at A for the symmetric distances "
            "AB=12 AC=7 AD=18 AE=13 AF=9 BC=14 BD=8 BE=16 BF=11 CD=10 CE=6 CF=15 DE=17 DF=5 EF=19. "
            "Work carefully, enumerate valid competitors internally, return the best tour and total length."
        ))])
        return {"messages": [RemoveMessage(id=_answer_id(state, "workbench-answer")), answer]}
    if "验证 Responses 流式思考" in _prompt(state):
        from tests.fixtures.responses.reasoning_model import invoke_reasoning_wire
        provider = "deepseek" if "deepseek" in _prompt(state) else "openai"
        answer = await invoke_reasoning_wire(provider, _answer_id(state, "reasoning-wire"), state["messages"])
        return {"messages": [RemoveMessage(id=_answer_id(state, "workbench-answer")), answer]}
    if "验证思维链" in _prompt(state):
        await asyncio.sleep(1)
        return {"messages": [AIMessage(id="chain-reasoning", content=[
            {"type": "reasoning", "reasoning": "核对第一次工具结果。"},
        ])]}
    if "验证流式最终回答" in _prompt(state):
        return {"messages": [await _stream_reply(
            _answer_id(state, "streamed-final"),
            ["最终回答的第一段。", "最终回答的第二段。"],
            delay_seconds=4,
        )]}
    if (
        "验证工具活动" in user_text
        or CASE_PROMPT in user_text
        or "phase6 工具审批" in user_text
        or "验证 MCP 图片预览" in user_text
        or "验证图片交付失败后继续" in user_text
    ):
        await asyncio.sleep(0.4)
        return {
            "messages": [AIMessage(id=_answer_id(state, "workbench-answer-final"), content=FULL_ANSWER)],
        }
    await asyncio.sleep(5 if state.get("todos") else 1.5)
    answer = PARTIAL_ANSWER if state.get("fault_pending", False) else FULL_ANSWER
    update: dict[str, object] = {
        "messages": [
            RemoveMessage(id=_answer_id(state, "workbench-answer")),
            AIMessage(id=_answer_id(state, "workbench-answer-final"), content=answer),
        ],
    }
    if state.get("todos") and not state.get("fault_pending", False):
        update["todos"] = [
            {"content": todo["content"], "status": "completed"}
            for todo in state["todos"]
        ]
    return update


async def chain_reply_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    await asyncio.sleep(1)
    return {"messages": [AIMessage(id="chain-candidate", content="候选回复正在生成")]}


async def chain_growth_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    await asyncio.sleep(1.5)
    return {"messages": [await _stream_reply("chain-candidate-growth", ["，继续", "增长。"])]}


async def chain_tool_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    await asyncio.sleep(1.5)
    return {"messages": [AIMessage(id="chain-second-tool", content="", tool_calls=[
        {"name": "fixture_second_tool", "args": {}, "id": "chain-call-2", "type": "tool_call"},
    ])]}


async def chain_finish_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    await asyncio.sleep(1)
    return {"messages": [
        ToolMessage(content="第二次工具结果", tool_call_id="chain-call-2"),
        AIMessage(id="chain-final", content=[
            {"type": "text", "text": "最终回复第一段。"},
            {"type": "text", "text": "最终回复第二段。"},
        ]),
    ]}


async def chain_final_growth_node(state: ChatState) -> dict[str, object]:
    if "验证思维链" not in _prompt(state):
        return {}
    await asyncio.sleep(1.5)
    return {"messages": [await _stream_reply("chain-final-growth", ["完整", "结论。"])]}


def fault_node(state: ChatState) -> dict[str, list[BaseMessage]]:
    """Fail after the partial answer is checkpointed for the retry test."""

    if state.get("fault_pending", False):
        raise RuntimeError("deterministic chat stream fault")
    return {}


def _fixture_run(state: ChatState, *, create=False):
    cfg = ensure_config().get("configurable", {})
    try:
        thread_id, transport_id = UUID(str(cfg["thread_id"])), UUID(str(cfg["run_id"]))
    except (KeyError, ValueError):
        return None
    prior = next((item for item in reversed(state.get("ui", [])) if item.get("name") == "run_activity" and item["props"].get("recordKind") == "run" and not item["props"].get("terminal")), None)
    if prior and not create:
        return RunSummaryRecord.model_validate(prior["props"]).model_copy(update={"transport_run_id": transport_id})
    return RunSummaryRecord(thread_id=thread_id, logical_run_id=transport_id, transport_run_id=transport_id, started_at=datetime.now(timezone.utc),
                            can_pause=True if "协作浏览器测试 暂停" in _prompt(state) else None,
                            can_steer=True if "协作浏览器测试" in _prompt(state) else None,
                            user_message_id=next((message.id for message in reversed(state.get("messages", [])) if isinstance(message, HumanMessage) and message.id), None)) if create else None


def fixture_start(state: ChatState):
    record = _fixture_run(state, create=True)
    if record:
        push_ui_message("run_activity", record.model_dump(mode="json", by_alias=True, exclude_none=True), id=f"run:{record.thread_id}:{record.logical_run_id}")
    return {}


def annotated_node(function, classification):
    async def invoke(state: ChatState):
        result = function(state)
        if inspect.isawaitable(result): result = await result
        record = _fixture_run(state)
        if record:
            for message in result.get("messages", []):
                if not isinstance(message, AIMessage): continue
                source = SourceActivityRecord(thread_id=record.thread_id, logical_run_id=record.logical_run_id, transport_run_id=record.transport_run_id, source_message_id=message.id, classification=classification, tool_displays=tool_ui_displays(message.tool_calls))
                push_ui_message("run_activity", source.model_dump(mode="json", by_alias=True, exclude_none=True), id=f"run-source:{record.logical_run_id}:{message.id}", message=message)
        return result
    return invoke


def fixture_finish(state: ChatState):
    result = fault_node(state)  # An exception cannot publish a successful terminal.
    record = _fixture_run(state)
    if record and "无结束记录" not in _prompt(state):
        terminal = record.model_copy(update={"terminal": "complete", "terminal_at": datetime.now(timezone.utc), "can_pause": None, "can_steer": None})
        push_ui_message("run_activity", terminal.model_dump(mode="json", by_alias=True, exclude_none=True), id=f"run:{record.thread_id}:{record.logical_run_id}")
    return result


builder = StateGraph(ChatState)
builder.add_node("chain_prelude", annotated_node(chain_prelude_node, "commentary"))
builder.add_node("activity", annotated_node(activity_node, "commentary"))
builder.add_node("approval", approval_node)
builder.add_node("answer", annotated_node(answer_node, "commentary"))
builder.add_node("complete", annotated_node(complete_node, "answer"))
builder.add_node("fault", fixture_finish)
builder.add_node("chain_reply", annotated_node(chain_reply_node, "commentary"))
builder.add_node("chain_growth", annotated_node(chain_growth_node, "commentary"))
builder.add_node("chain_tool", annotated_node(chain_tool_node, "commentary"))
builder.add_node("chain_finish", annotated_node(chain_finish_node, "answer"))
builder.add_node("chain_final_growth", annotated_node(chain_final_growth_node, "answer"))
builder.add_node("fixture_start", fixture_start)
builder.add_edge(START, "fixture_start")
builder.add_conditional_edges(
    "fixture_start",
    lambda state: "chain_prelude" if "验证思维链" in _prompt(state) else "activity",
    {"chain_prelude": "chain_prelude", "activity": "activity"},
)
builder.add_edge("chain_prelude", "activity")
builder.add_edge("activity", "approval")
builder.add_edge("approval", "answer")
builder.add_edge("answer", "complete")
builder.add_conditional_edges(
    "complete",
    lambda state: "chain_reply" if "验证思维链" in _prompt(state) else "fault",
    {"chain_reply": "chain_reply", "fault": "fault"},
)
builder.add_edge("chain_reply", "chain_growth")
builder.add_edge("chain_growth", "chain_tool")
builder.add_edge("chain_tool", "chain_finish")
builder.add_edge("chain_finish", "chain_final_growth")
builder.add_edge("chain_final_growth", "fault")
builder.add_edge("fault", END)
agent = builder.compile()
