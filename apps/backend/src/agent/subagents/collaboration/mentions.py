"""Read structured role mentions from the current human message."""

import json
import re
from dataclasses import replace
from uuid import UUID, uuid4

from langchain.agents.middleware import AgentMiddleware, ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

KNOWLEDGE_WAIT_SECONDS = 120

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


def _knowledge_tasks_to_join(messages):
    start_calls = set()
    reads = {}
    pending = {}
    for message in messages:
        if isinstance(message, HumanMessage):
            start_calls.clear()
            reads.clear()
            pending.clear()
        elif isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["name"] == "start_async_task" and call["args"].get("role_id") == "knowledge-researcher":
                    start_calls.add(call["id"])
                if call["name"] in {"wait_async_task", "check_async_task"}:
                    reads[call["id"]] = call["args"].get("task_id")
        elif isinstance(message, ToolMessage):
            call_id = message.tool_call_id
            if call_id not in start_calls and call_id not in reads and message.name != "cancel_async_task":
                continue
            try:
                result = json.loads(message.content) if isinstance(message.content, str) else None
            except ValueError:
                result = None
            result = result if isinstance(result, dict) else {}
            task = result.get("task_id") or result.get("id") or reads.get(call_id)
            try:
                task = str(UUID(task)) if isinstance(task, str) else None
            except ValueError:
                task = None
            if task is None:
                continue
            if call_id in start_calls and result.get("status") in {"starting", "running", "completed"}:
                pending[task] = None
            elif result.get("status") not in {"starting", "running"}:
                pending.pop(task, None)
    return tuple(pending)


class WaitForKnowledgeTasks(AgentMiddleware):
    """Collect current-turn knowledge before opening another parent model step."""

    async def awrap_model_call(self, request, handler):
        messages = request.state.get("messages", request.messages)
        task_ids = _knowledge_tasks_to_join(messages)
        if not task_ids or not any(getattr(tool, "name", None) == "wait_async_task" for tool in request.tools):
            return await handler(request)
        return ModelResponse(result=[AIMessage(content="", tool_calls=[
            {
                "name": "wait_async_task",
                "id": f"knowledge_wait_{uuid4().hex}",
                "args": {"task_id": task_id, "timeout_seconds": KNOWLEDGE_WAIT_SECONDS},
            }
            for task_id in task_ids
        ])])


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
                "The user selected these roles: " + ", ".join(pending)
                + ". Delegate each role its own task using the exact role_id. For dependent tasks, "
                "wait for the prerequisite result before dispatching the next role."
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
        if (
            message is None or len(selected) != 1 or not pending
            or not response.result or not isinstance(response.result[-1], AIMessage)
        ):
            return response
        last = response.result[-1]
        if last.tool_calls:
            return response
        instructions = _MENTION.sub("", message.text).strip()
        role = pending[0]
        fallback = last.model_copy(update={
            "content": "",
            "tool_calls": [{
                "name": "start_async_task",
                "args": {
                    "role_id": role,
                    "task_name": instructions[:120] or role.split(":")[-1],
                    "description": instructions[:10000] or "Complete the task requested in the current user message.",
                },
                "id": f"mentioned_{last.id}_0",
                "type": "tool_call",
            }],
        })
        return replace(response, result=[*response.result[:-1], fallback])

    async def awrap_tool_call(self, request, handler):
        if request.tool_call.get("name") == "task":
            from src.agent.tools.errors import tool_error_message

            return tool_error_message(
                request.tool_call, "Use an asynchronous role to delegate this task.",
                {"category": "ACTION_UNREGISTERED"},
            )
        return await handler(request)
