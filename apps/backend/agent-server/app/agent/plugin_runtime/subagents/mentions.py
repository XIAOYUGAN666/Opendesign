"""Read structured role mentions from the current human message."""

import re
from dataclasses import replace

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from app.agent.tool_error import tool_error_message

_MENTION = re.compile(
    r":subagent\[[^\[\]\r\n]{1,200}\]\{name=([a-z0-9_.-]+(?:@[a-z0-9_.-]+:[a-z0-9_.-]+)?)\}"
)


def selected_roles(messages):
    message = next((message for message in reversed(messages) if isinstance(message, HumanMessage)), None)
    if message is None:
        return None, ()
    content = message.content if isinstance(message.content, list) else [message.content]
    selections = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            block = block.get("text")
        if isinstance(block, str):
            selections.extend(_MENTION.findall(block))
    return message, tuple(dict.fromkeys(selections))


def _attempted_roles(messages):
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["name"] == "start_async_task":
                    yield call["args"].get("role_id")


class RoleMentionMiddleware(AgentMiddleware):
    def __init__(self, roles, effective=None):
        self.roles = {role.id for role in roles}
        self.effective = effective
        self._reconciled = False
        self._completions = []

    async def awrap_model_call(self, request, handler):
        request = request.override(tools=[
            tool for tool in request.tools if getattr(tool, "name", None) != "task"
        ])
        message, selected = selected_roles(request.state.get("messages", []))
        if not self._reconciled and self.effective is not None:
            from .tools import _execute_child_action

            self._completions = await _execute_child_action(
                request.runtime.store, "completions",
                self.effective.thread_id, self.effective.logical_run_id,
            )
            self._reconciled = True
        attempted = set(_attempted_roles(request.state.get("messages", [])))
        pending = [role for role in selected if role in self.roles and role not in attempted]
        unavailable = [role for role in selected if role not in self.roles]
        instructions = []
        if self._completions:
            # Results are read via the normal typed tool after the parent starts a new Run.
            ids = ", ".join(item["id"] for item in self._completions)
            instructions.append("Unreviewed child runs from earlier turns: " + ids + ". Use check_async_task to retrieve their results.")
        if pending:
            instructions.append(
                "The user explicitly selected these delegated roles. Start one asynchronous task "
                "for each using its exact role_id and a concise task name: " + ", ".join(pending)
            )
        if unavailable:
            instructions.append(
                "Report that the selected roles are unavailable for this run: " + ", ".join(unavailable)
            )
        if not instructions:
            return await handler(request)
        content = request.system_message.content_blocks if request.system_message else []
        response = await handler(request.override(system_message=SystemMessage(content=[
            *content, {"type": "text", "text": "\n".join(instructions)},
        ])))
        if message is None or not pending or not response.result or not isinstance(response.result[-1], AIMessage):
            return response
        last = response.result[-1]
        if last.tool_calls:
            return response
        instructions = _MENTION.sub("", message.text).strip()
        fallback = last.model_copy(update={
            "content": "",
            "tool_calls": [{
                "name": "start_async_task",
                "args": {
                    "role_id": role,
                    "task_name": instructions[:120] or role.split(":")[-1],
                    "description": instructions[:10000] or "Complete the task requested in the current user message.",
                },
                "id": f"mentioned_{last.id}_{index}",
                "type": "tool_call",
            } for index, role in enumerate(pending)],
        })
        return replace(response, result=[*response.result[:-1], fallback])

    async def awrap_tool_call(self, request, handler):
        if request.tool_call.get("name") == "task":
            return tool_error_message(
                request.tool_call, "Use an asynchronous role to delegate this task.",
                {"category": "ACTION_UNREGISTERED"},
            )
        return await handler(request)
