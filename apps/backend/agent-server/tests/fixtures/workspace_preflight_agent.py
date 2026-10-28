from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID
import inspect

from langchain_core.runnables import ensure_config
from app.agent.params.middleware.run_activity import RunSummaryRecord, SourceActivityRecord

from langchain.agents.middleware.todo import Todo
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, RemoveMessage, ToolMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from langgraph.types import interrupt


FULL_ANSWER = "OpenDesign deterministic streamed answer for chat verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."

_consumed_fault_inputs: set[str] = set()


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
    if "验证工具活动" not in prompt and "phase6 工具审批" not in prompt and "验证思维链" not in prompt:
        return {}
    if "验证思维链" in prompt:
        await asyncio.sleep(1.5)
    tool_count = 1 if "phase6 工具审批" in prompt else 2
    tool_calls = [
        {
            "name": f"fixture_tool_{index}",
            "args": {"index": index},
            "id": f"fixture-tool-{index}",
            "type": "tool_call",
        }
        for index in range(1, tool_count + 1)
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
    if "验证工具活动" in user_text or "phase6 工具审批" in user_text or "验证思维链" in user_text:
        await asyncio.sleep(3 if "取消" in user_text else 1.2)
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
    if "验证工具活动" in user_text or "phase6 工具审批" in user_text:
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
                source = SourceActivityRecord(thread_id=record.thread_id, logical_run_id=record.logical_run_id, transport_run_id=record.transport_run_id, source_message_id=message.id, classification=classification)
                push_ui_message("run_activity", source.model_dump(mode="json", by_alias=True, exclude_none=True), id=f"run-source:{record.logical_run_id}:{message.id}", message=message)
        return result
    return invoke


def fixture_finish(state: ChatState):
    result = fault_node(state)  # An exception cannot publish a successful terminal.
    record = _fixture_run(state)
    if record and "无结束记录" not in _prompt(state):
        terminal = record.model_copy(update={"terminal": "complete", "terminal_at": datetime.now(timezone.utc)})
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
