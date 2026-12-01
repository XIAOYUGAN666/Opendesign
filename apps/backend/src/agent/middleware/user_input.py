"""Prepare a recoverable checkpoint before the waiting question tool runs."""

from collections.abc import Sequence
from typing import Any

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage, ToolCall, ToolMessage
from langgraph.runtime import Runtime

from src.agent.tools.user_input import prompt_for_call
from src.agent.tools.user_input_contract import WAIT_TOOL, UserInputArgs


class UserInputState(AgentState[Any], total=False):
    effective_run_context: dict[str, object]
    workspace_draft: dict[str, object] | None


def _replan(calls: Sequence[ToolCall], reason: str) -> dict[str, Any]:
    return {
        "messages": [
            ToolMessage(content=reason, tool_call_id=call_id, name=call["name"], status="error")
            for call in calls
            if (call_id := call.get("id"))
        ],
        "jump_to": "model",
    }


class UserInputMiddleware(AgentMiddleware[UserInputState, Any]):
    state_schema = UserInputState

    def __init__(self, workspace_scope: Any) -> None:
        self._scope = workspace_scope

    @hook_config(can_jump_to=["model"])
    async def aafter_model(
        self, state: UserInputState, runtime: Runtime[Any]
    ) -> dict[str, Any] | None:
        message = state["messages"][-1]
        if not isinstance(message, AIMessage):
            return None
        calls = message.tool_calls
        if not any(call.get("name") == WAIT_TOOL for call in calls):
            return None
        if len(calls) != 1 or message.invalid_tool_calls or not (call_id := calls[0].get("id")):
            return _replan(
                calls, "The entire batch was withheld. Request waiting user input on its own."
            )
        effective = getattr(self._scope, "effective_run_context", None)
        if self._scope is None or effective is None:
            return _replan(calls, "Waiting for structured input is unavailable in this run.")
        try:
            prompt = prompt_for_call(
                UserInputArgs.model_validate(calls[0]["args"]),
                {"effective_run_context": effective.storage_value()},
                call_id,
                "blocking",
            )
            draft = await self._scope.seal_pending_draft(str(prompt.requestId))
        except (KeyError, TypeError, ValueError, RuntimeError):
            return _replan(
                calls, "The current task could not be safely paused. Ask in the conversation."
            )
        return {
            "effective_run_context": effective.storage_value(),
            "workspace_draft": draft.storage_value() if draft else None,
        }
