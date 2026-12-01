"""Model tools for the Agent Server's waiting and asynchronous user input."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Annotated, Any
from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolArg
from langgraph.graph.ui import push_ui_message
from langgraph.types import Command, interrupt

from src.agent.tools.user_input_contract import (
    ASYNC_TOOL,
    USER_INPUT_UI,
    WAIT_TOOL,
    Mode,
    UserInputArgs,
    UserInputPromptV1,
    UserInputQuestionArgs,
    UserInputResponseV1,
    build_prompt,
    resolve_history,
)


class _RuntimeUserInputArgs(UserInputArgs):
    runtime: Annotated[Any, InjectedToolArg]


def eligible_user_input_tool_names(effective: object | None, *, can_steer: bool) -> frozenset[str]:
    if effective is None:
        return frozenset()
    return frozenset({WAIT_TOOL, ASYNC_TOOL} if can_steer else {WAIT_TOOL})


def prompt_for_call(
    args: UserInputArgs, state: Mapping[str, object], tool_call_id: str, mode: Mode
) -> UserInputPromptV1:
    context = state.get("effective_run_context")
    if not isinstance(context, Mapping):
        raise TypeError("questionUnavailable")
    return build_prompt(
        args,
        thread_id=UUID(str(context.get("threadId"))),
        logical_run_id=UUID(str(context.get("logicalRunId"))),
        tool_call_id=tool_call_id,
        mode=mode,
    )


def _prompt(
    questions: list[UserInputQuestionArgs], runtime: ToolRuntime, mode: Mode
) -> UserInputPromptV1:
    if not runtime.tool_call_id:
        raise ValueError("questionUnavailable")
    return prompt_for_call(
        UserInputArgs.model_validate({"questions": questions}),
        runtime.state,
        runtime.tool_call_id,
        mode,
    )


@tool(WAIT_TOOL, args_schema=_RuntimeUserInputArgs)
def request_user_input(questions: list[UserInputQuestionArgs], runtime: ToolRuntime) -> ToolMessage:
    """Ask the user up to three short questions and wait when the next action depends on the answer."""
    prompt = _prompt(questions, runtime, "blocking")
    history = resolve_history(
        prompt, UserInputResponseV1.model_validate(interrupt(prompt.model_dump(mode="json")))
    )
    artifact = history.model_dump(mode="json")
    return ToolMessage(
        name=WAIT_TOOL,
        tool_call_id=runtime.tool_call_id,
        content=json.dumps(
            {"status": history.status, "answers": artifact["answers"]}, ensure_ascii=False
        ),
        artifact=artifact,
    )


@tool(ASYNC_TOOL, args_schema=_RuntimeUserInputArgs)
def request_user_input_async(
    questions: list[UserInputQuestionArgs], runtime: ToolRuntime
) -> Command[Any]:
    """Ask the user up to three short questions while continuing independent work."""
    prompt = _prompt(questions, runtime, "async")
    request_id = str(prompt.requestId)
    evt = push_ui_message(
        USER_INPUT_UI, prompt.model_dump(mode="json"), id=request_id, state_key=None
    )
    message = ToolMessage(
        name=ASYNC_TOOL,
        tool_call_id=runtime.tool_call_id,
        content=json.dumps({"accepted": True, "requestId": request_id}, separators=(",", ":")),
    )
    return Command(update={"ui": [evt], "messages": [message]})
