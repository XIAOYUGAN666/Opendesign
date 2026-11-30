"""Thread-scoped MCP subscriptions and read-only state projection."""

from uuid import UUID

from pydantic import BaseModel

from .common import _runtime


class ThreadMcpServer(BaseModel):
    id: str
    pluginId: str
    ready: bool
    reason: str | None
    tools: list[str]


class ThreadMcpState(BaseModel):
    servers: list[ThreadMcpServer]


async def mcp_status(request):
    runtime = _runtime(request)
    thread_id = str(UUID(request.path_params["threadId"]))
    await _validate_thread(thread_id)
    preferences = runtime.preferences.read().values
    return ThreadMcpState.model_validate({"servers": [
        {"id": binding.server, "pluginId": binding.plugin_id, "ready": status["ready"], "reason": status["error"],
         "tools": sorted(name for name in status["tools"]
                         if preferences.get(("tool", binding.plugin_id, binding.server, name), True))
         if status["ready"] else []}
        for binding, status in runtime.sessions.read_thread_status(thread_id).items()
    ]}).model_dump()


async def subscription(request):
    runtime = _runtime(request)
    thread_id = str(UUID(request.path_params["threadId"]))
    subscription_id = str(UUID(request.path_params["subscriptionId"]))
    if request.method == "PUT":
        await _validate_thread(thread_id)
        await runtime.subscribe_thread(thread_id, subscription_id)
    else:
        runtime.unsubscribe_thread(thread_id, subscription_id)
    return {"ok": True}


async def _validate_thread(thread_id):
    from src.interfaces.langgraph.auth import _bound_thread_metadata, _revalidate_binding

    try:
        _, binding = await _bound_thread_metadata(UUID(thread_id))
        await _revalidate_binding(binding)
    except Exception as error:
        raise ValueError("threadUnavailable") from error
