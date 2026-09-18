from __future__ import annotations

from typing import Any, Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware

_READONLY_TOOLS = frozenset(
    {
        "read_file",
        "read_file_or_folder",
        "list_dir",
        "glob",
        "grep",
        "search",
        "find_by_name",
        "grep_search",
        "view_file",
        "inspect_file",
        "fetch_web_page",
        "search_knowledge",
        "get_knowledge_detail",
        "list_knowledge",
    }
)


class ProjectSessionMiddleware(AgentMiddleware):
    """Bridge the graph's terminal hook to an already exact Project session."""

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
        if tool_name not in _READONLY_TOOLS:
            self._has_mutations = True
        return await handler(request)

    async def aafter_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del runtime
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
                await self._session.finish(has_mutations=has_mutations, keep_alive=True)
            except TypeError:
                await self._session.finish()
            self._finished = True
        return None
