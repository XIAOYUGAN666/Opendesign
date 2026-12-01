"""Deterministic browser fixture for the two production user-input tools."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

import workspace_preflight_control_api as fixture_workspace
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.config import get_config
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.ui import AnyUIMessage, push_ui_message, ui_message_reducer
from langgraph.prebuilt import ToolNode
from pydantic import SecretStr
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from workspace_preflight_control_api import _authorized
from workspace_preflight_control_api import app as workspace_app

from src.agent.approvals.state_client import ApprovalStateClient
from src.agent.middleware.run_activity import RunSummaryRecord
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.tools.user_input import prompt_for_call, request_user_input, request_user_input_async
from src.agent.tools.user_input_contract import (
    USER_INPUT_MAIL,
    UserInputArgs,
    UserInputPromptV1,
    UserInputResponseV1,
    resolve_history,
)
from src.agent.workspace.environment import PermissionProfileControlEnvironment
from src.interfaces.langgraph.approval_resume import (
    ApprovalResumeCoordinator,
    ApprovalResumeMiddleware,
)
from src.interfaces.langgraph.routes.plugin_management.common import _body
from src.interfaces.langgraph.thread_execution_contract import (
    UserInputSteerReceipt,
    UserInputSteerRequest,
)

QUESTIONS = [{"title": "请选择基准轴网", "options": ["轴网 A", "轴网 B"]}]
# LangGraph imports the graph and HTTP application independently. A normally
# imported fixture module supplies the same state to both import instances.
POSITION: dict[tuple[str, str], tuple[UserInputPromptV1, asyncio.Queue[UserInputResponseV1]]] = (
    vars(fixture_workspace).setdefault("_user_input_positions", {})
)


class State(MessagesState):
    effective_run_context: dict
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]
    asynchronous: bool
    summary: dict


def prepare(state: State):
    config = get_config()
    thread = UUID(str(config["configurable"]["thread_id"]))
    logical = uuid4()
    is_async = "异步提问" in state["messages"][-1].text
    context = EffectiveRunContext(
        workspace_id=uuid4(),
        workspace_binding_version=1,
        thread_id=thread,
        logical_run_id=logical,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
        web_access_enabled=False,
    ).storage_value()
    summary = RunSummaryRecord(
        thread_id=thread,
        logical_run_id=logical,
        transport_run_id=uuid4(),
        started_at=datetime.now(UTC),
        can_steer=is_async,
        user_message_id=state["messages"][-1].id,
    ).model_dump(mode="json", by_alias=True)
    push_ui_message("run_activity", summary, id=str(logical))
    call = f"question-{logical}"
    if is_async:
        prompt = prompt_for_call(
            UserInputArgs.model_validate({"questions": QUESTIONS}),
            {
                "effective_run_context": context,
            },
            call,
            "async",
        )
        POSITION[(str(thread), str(logical))] = (prompt, asyncio.Queue(maxsize=1))
    return {
        "effective_run_context": context,
        "summary": summary,
        "asynchronous": is_async,
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": call,
                        "name": request_user_input_async.name
                        if is_async
                        else request_user_input.name,
                        "args": {"questions": QUESTIONS},
                    }
                ],
            )
        ],
    }


def independent(state: State):
    del state
    return {"messages": [AIMessage(content="独立检查已完成")]}


async def finish(state: State):
    summary = state["summary"]
    messages = []
    if state["asynchronous"]:
        key = (summary["threadId"], summary["logicalRunId"])
        prompt, queue = POSITION[key]
        try:
            reply = await asyncio.wait_for(queue.get(), timeout=45)
        finally:
            POSITION.pop(key, None)
        history = resolve_history(prompt, reply)
        text = "\n".join(f"{item.question}\n{item.answer}" for item in history.answers)
        messages.append(
            HumanMessage(
                id=str(reply.messageId),
                content=text or "已跳过提问",
                additional_kwargs={USER_INPUT_MAIL: history.model_dump(mode="json")},
            )
        )
    messages.append(AIMessage(content="会话已收到回复"))
    push_ui_message(
        "run_activity",
        {
            **summary,
            "terminal": "complete",
            "terminalAt": datetime.now(UTC).isoformat(),
        },
        id=summary["logicalRunId"],
    )
    return {"messages": messages}


async def steer(request):
    if not _authorized(request):
        return JSONResponse({"error": {"category": "forbidden"}}, status_code=403)
    value = await _body(request, UserInputSteerRequest)
    thread = request.path_params["thread_id"]
    entry = POSITION.get((thread, value.expectedLogicalTurnId))
    if entry is None or entry[1].full():
        return JSONResponse({"error": {"category": "steerStaleTurn"}}, status_code=409)
    prompt, queue = entry
    response = UserInputResponseV1.model_validate(
        value.model_dump(exclude={"kind", "expectedLogicalTurnId"})
    )
    resolve_history(prompt, response)
    queue.put_nowait(response)
    return JSONResponse(
        UserInputSteerReceipt(
            threadId=thread,
            logicalTurnId=value.expectedLogicalTurnId,
            requestId=value.requestId,
            messageId=value.messageId,
            status="accepted",
        ).model_dump(mode="json")
    )


agent = (
    StateGraph(State)
    .add_node("prepare", prepare)
    .add_node("tools", ToolNode([request_user_input, request_user_input_async]))
    .add_node("independent", independent)
    .add_node("finish", finish)
    .add_edge(START, "prepare")
    .add_edge("prepare", "tools")
    .add_conditional_edges(
        "tools", lambda state: "independent" if state["asynchronous"] else "finish"
    )
    .add_edge("independent", "finish")
    .compile()
)

app = Starlette(
    routes=[
        Route("/threads/{thread_id}/execution/steer", steer, methods=["POST"]),
        *workspace_app.routes,
    ]
)
app.add_middleware(
    ApprovalResumeMiddleware,
    coordinator=ApprovalResumeCoordinator(
        ApprovalStateClient(
            PermissionProfileControlEnvironment(
                agent_server_url="http://127.0.0.1:8123",
                agent_server_runtime_token=SecretStr("e2e-development-access-token"),
            )
        )
    ),
)
