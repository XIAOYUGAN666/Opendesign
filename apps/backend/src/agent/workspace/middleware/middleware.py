from __future__ import annotations

from typing import Any, Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware

from src.agent.graphs.backend.factory import is_local_backend_path
from src.agent.tools.user_input_contract import USER_INPUT_TOOLS

_READONLY_TOOLS = frozenset(
    {
        *USER_INPUT_TOOLS,
        "read_file",
        "read_file_or_folder",
        "list_dir",
        "ls",
        "glob",
        "grep",
        "search",
        "find_by_name",
        "grep_search",
        "view_file",
        "inspect_file",
        "fetch_web_page",
        "web_search",
        "web_fetch",
    }
)
_WORKSPACE_TOOLS = frozenset(
    {
        "read_file",
        "read_file_or_folder",
        "ls",
        "write_file",
        "edit_file",
        "list_dir",
        "glob",
        "grep",
        "find_by_name",
        "grep_search",
        "execute",
    }
)
_ROUTED_READ_PATH_ARGS = {
    "read_file": "file_path",
    "ls": "path",
    "glob": "path",
    "grep": "path",
}


def _needs_workspace(tool_name: str, tool_call: Any) -> bool:
    if tool_name not in _WORKSPACE_TOOLS:
        return False
    path_arg = _ROUTED_READ_PATH_ARGS.get(tool_name)
    if path_arg is None:
        return True
    args = tool_call.get("args") if isinstance(tool_call, dict) else getattr(tool_call, "args", None)
    path = args.get(path_arg) if isinstance(args, dict) else None
    return not (isinstance(path, str) and is_local_backend_path(path))


class WorkspaceSessionMiddleware(AgentMiddleware):
    """Bridge the graph's terminal hook to an already exact Workspace session."""

    def __init__(self, session: Any, effective_run_context: object | None = None) -> None:
        self._session = session
        self.effective_run_context = effective_run_context
        self._finished = False
        self._has_mutations = False

    async def abefore_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del state, runtime
        if self.effective_run_context is None:
            return None
        storage_value = getattr(self.effective_run_context, "storage_value", None)
        if not callable(storage_value):
            return None
        return {"effective_run_context": storage_value()}

    async def awrap_tool_call(
        self,
        request: Any,
        handler: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        tool_call = getattr(request, "tool_call", None)
        tool_name = ""
        if isinstance(tool_call, dict):
            tool_name = tool_call.get("name", "")
        elif hasattr(tool_call, "name"):
            tool_name = getattr(tool_call, "name", "")
        if tool_name in _WORKSPACE_TOOLS:
            self._mark_timing("first_file_tool")
        if _needs_workspace(tool_name, tool_call):
            ensure_workspace = getattr(self._session, "ensure_workspace", None)
            if callable(ensure_workspace):
                await ensure_workspace()
                self._refresh_effective_run_context(request)
        if tool_name not in _READONLY_TOOLS:
            self._has_mutations = True
        return await handler(request)

    async def aafter_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del runtime
        self._mark_timing("last_model_output")
        # Checkpoint continuation can enter at the model, bypassing abefore_agent.
        context = getattr(self._session, "effective_run_context", None)
        storage_value = getattr(context, "storage_value", None)
        if callable(storage_value):
            current = storage_value()
            if state.get("effective_run_context") != current:
                return {"effective_run_context": current}
        return None
        return None

    async def aafter_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del runtime
        clear_draft_reference = (
            isinstance(state, dict) and state.get("workspace_draft") is not None
        )
        if not self._finished:
            has_mutations = self._has_mutations
            if not has_mutations and isinstance(state, dict):
                messages = state.get("messages", [])
                for msg in reversed(messages):
                    if getattr(msg, "type", None) == "tool":
                        name = getattr(msg, "name", "")
                        if name not in _READONLY_TOOLS:
                            has_mutations = True
                            break
                    tool_calls = getattr(msg, "tool_calls", None)
                    if tool_calls and isinstance(tool_calls, list):
                        for call in tool_calls:
                            cname = (
                                call.get("name", "")
                                if isinstance(call, dict)
                                else getattr(call, "name", "")
                            )
                            if cname not in _READONLY_TOOLS:
                                has_mutations = True
                                break
                        if has_mutations:
                            break

            try:
                finish_if_started = getattr(self._session, "finish_if_started", None)
                if callable(finish_if_started):
                    await finish_if_started(has_mutations=has_mutations)
                else:
                    try:
                        await self._session.finish(has_mutations=has_mutations, keep_alive=True)
                    except TypeError:
                        await self._session.finish()
                finalize_pending_draft = getattr(
                    self._session, "finalize_pending_draft", None
                )
                if callable(finalize_pending_draft):
                    await finalize_pending_draft()
                self._finished = True
            finally:
                self._log_timing_summary()
        return {"workspace_draft": None} if clear_draft_reference else None

    def _mark_timing(self, phase: str) -> None:
        mark = getattr(self._session, "timing", None)
        if mark is None:
            return
        mark_phase = getattr(mark, "mark", None)
        if callable(mark_phase):
            try:
                mark_phase(phase)
            except Exception:
                return

    def _log_timing_summary(self) -> None:
        timing = getattr(self._session, "timing", None)
        log_summary = getattr(timing, "log_summary", None)
        if callable(log_summary):
            try:
                log_summary()
            except Exception:
                return

    def _refresh_effective_run_context(self, request: Any) -> None:
        context = getattr(self._session, "effective_run_context", None)
        storage_value = getattr(context, "storage_value", None)
        state = getattr(request, "state", None)
        if callable(storage_value) and isinstance(state, dict):
            state["effective_run_context"] = storage_value()
