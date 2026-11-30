from __future__ import annotations

import logging
import asyncio
from collections.abc import Awaitable, Callable

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from langgraph.config import get_config
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import RunnableBinding
from langchain_core.runnables.config import ensure_config, set_config_context
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_openai import ChatOpenAI

from src.agent.middleware.runtime.context import coerce_runtime_context
from src.agent.models.environment import ModelEnvironment
from src.agent.models.factory import create_model
from src.agent.models.selection import ModelSelection, resolve_model_selection


@wrap_model_call
async def project_mcp_tool_schemas(request: ModelRequest, handler):
    model = request.model
    while isinstance(model, RunnableBinding):
        model = model.bound
    if not isinstance(model, ChatOpenAI) or not model.use_responses_api:
        return await handler(request)

    # Responses can make optional fields required when strict is omitted.
    # Dispatch still validates the original connector schema and arguments.
    tools = [
        convert_to_openai_tool(tool, strict=False)
        if isinstance(tool, BaseTool) and (tool.metadata or {}).get("plugin_package_id")
        else tool
        for tool in request.tools
    ]
    return await handler(request.override(tools=tools))


async def invoke_without_streaming(request: ModelRequest, handler) -> ModelResponse:
    """Hold one model response until its caller validates the real node output."""
    def protected_model(model):
        if isinstance(model, RunnableBinding):
            return model.model_copy(update={"bound": protected_model(model.bound)})
        if not isinstance(model, BaseChatModel):
            raise TypeError("unsupported protected model")
        return model.model_copy(update={"disable_streaming": True})

    config = ensure_config()
    config = {**config, "tags": list(dict.fromkeys([*config.get("tags", []), "nostream"]))}
    protected = request.override(
            model=protected_model(request.model),
            model_settings={**request.model_settings, "stream": False},
        )
    # The public helper yields a copied Context, rather than mutating this task.
    with set_config_context(config) as model_context:
        return await asyncio.create_task(handler(protected), context=model_context)


def _reasoning_bind_kwargs(selection: ModelSelection) -> dict[str, object]:
    effort = selection.reasoning_effort
    if effort is None:
        return {}

    provider, _ = selection.model.split(":", maxsplit=1)
    if provider == "openai":
        if effort == "none":
            return {"reasoning": {"effort": "none"}}
        return {"reasoning": {"effort": effort, "summary": "detailed"}}
    if provider == "deepseek":
        return {"reasoning_effort": effort}
    return {}


def create_runtime_model_middleware(
    model_environment: ModelEnvironment,
    logger: logging.Logger,
):
    @wrap_model_call
    async def dynamic_model_switcher(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        runtime_context = coerce_runtime_context(request.runtime.context)
        selection = resolve_model_selection(runtime_context, logger)
        model = create_model(selection.model, model_environment)
        metadata = get_config().setdefault("metadata", {})
        metadata["context.model"] = selection.model
        metadata.pop("context.reasoning_effort", None)
        if selection.reasoning_effort is not None:
            metadata["context.reasoning_effort"] = selection.reasoning_effort
            bind_kwargs = _reasoning_bind_kwargs(selection)
            if bind_kwargs:
                model = model.bind(**bind_kwargs)
        return await handler(request.override(model=model))

    return dynamic_model_switcher
