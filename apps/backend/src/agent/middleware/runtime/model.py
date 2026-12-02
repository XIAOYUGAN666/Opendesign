from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import NotRequired
from uuid import UUID

import httpx
import openai
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ModelRequest,
    ModelResponse,
    wrap_model_call,
)
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableBinding
from langchain_core.runnables.config import ensure_config, set_config_context
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_openai import ChatOpenAI
from langgraph.config import get_config
from langgraph.types import Command

from src.agent.middleware.runtime.context import coerce_runtime_context
from src.agent.models.environment import ModelEnvironment
from src.agent.models.factory import create_model, observe_responses_items
from src.agent.models.responses_item_stream import (
    ProviderStreamFailed,
    SamplingPreempted,
    stopped_response,
)
from src.agent.models.selection import ModelSelection, resolve_model_selection
from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.tasks import TaskRepository, TurnKey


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


class CollaborationSamplingState(AgentState):
    collaboration_stream_error: NotRequired[str | None]


async def wait_for_root_resume(repository: TaskRepository, turn: TurnKey) -> None:
    if await repository.root_pause_state(turn, reach_boundary=True) != "paused":
        return
    while await repository.root_pause_state(turn) == "paused":
        await asyncio.sleep(0.25)


class RootPauseMiddleware(AgentMiddleware):
    """Gate the model step before sampling and before handing work to tools."""

    def __init__(self, repository: TaskRepository, turn: TurnKey):
        self.repository = repository
        self.turn = turn

    async def awrap_model_call(self, request, handler):
        # Earlier tool batches have already settled before this model step.
        await wait_for_root_resume(self.repository, self.turn)
        response = await handler(request)
        await wait_for_root_resume(self.repository, self.turn)
        return response


class CollaborationSamplingMiddleware(AgentMiddleware):
    """Drain eligible mail at completed item boundaries within the active graph turn."""

    state_schema = CollaborationSamplingState

    def __init__(self, repository: TaskRepository, turn: TurnKey, *, retries: int = 2, pausable: bool = False):
        self.repository = repository
        self.turn = turn
        self.retries = retries
        self.pausable = pausable

    async def _ack(self, messages, ui=()):
        sequences = tuple(
            sequence
            for message in messages
            if type(sequence := message.additional_kwargs.get("collaboration_mail", {}).get("sequence")) is int
        )
        if sequences:
            await self.repository.ack_checkpoint(self.turn, sequences)
        if ui:
            from langgraph.graph.ui import delete_ui_message

            from src.agent.tools.user_input_contract import USER_INPUT_MAIL, USER_INPUT_UI

            pending = {item.get("id") for item in ui
                       if isinstance(item, dict) and item.get("name") == USER_INPUT_UI}
            for message in messages:
                reply = message.additional_kwargs.get(USER_INPUT_MAIL)
                if isinstance(reply, dict) and (request_id := reply.get("requestId")) in pending:
                    delete_ui_message(request_id)
                    pending.remove(request_id)

    async def abefore_agent(self, state, runtime):
        return {"collaboration_stream_error": None}

    async def aafter_model(self, state, runtime):
        if error := state.get("collaboration_stream_error"):
            raise ProviderStreamFailed(error)

    async def aafter_agent(self, state, runtime):
        await self._ack(state["messages"], state.get("ui", ()))
        agent = await self.repository.agent_for_thread(self.turn.thread_id)
        raw_run = get_config().get("configurable", {}).get("run_id")
        if agent is not None and agent.path.is_root and raw_run:
            await self.repository.finalize_turn(self.turn, physical_id=UUID(str(raw_run)))
            SubagentService.clear_steer(self.turn)

    async def awrap_model_call(self, request, handler):
        if request.model_settings.get("stream") is False:
            return await handler(request)
        proposed = []
        completed_calls: set[str] = set()
        cursor = None
        failed = 0

        async def observe(point):
            if point.call_id is not None:
                completed_calls.add(point.call_id)
            if point.final_answer:
                await self.repository.mark_answer_seen(self.turn)
                return False
            return point.can_receive and (
                await self.repository.has_pending_after(self.turn, cursor)
                or (self.pausable and await self.repository.root_pause_state(self.turn) in {"pausing", "paused"})
            )

        adapted = observe_responses_items(request.model, observe)
        if adapted is None:
            return await handler(request)
        await self._ack(request.state["messages"], request.state.get("ui", ()))
        if await self.repository.sampling_started(self.turn) or await self.repository.has_steer(self.turn):
            cursor = await self._append_mail(proposed)

        while True:
            completed_calls.clear()
            sample = await self.repository.begin_sample(self.turn, through=cursor)
            try:
                context = [self._model_context(message) for message in (*request.messages, *proposed)]
                response = await handler(request.override(model=adapted, messages=context))
            except SamplingPreempted as interrupted:
                final = any(item.is_final for item in interrupted.output)
                has_tool = any(item.boundary.kind == "function_call" for item in interrupted.output)
                if final and not has_tool and await self.repository.finish_uncontinued_sampling(self.turn):
                    produced = stopped_response(interrupted.output, preserve_final=True)
                    return ModelResponse(result=[*proposed, *produced])
                proposed.extend(stopped_response(interrupted.output))
                if self.pausable:
                    await wait_for_root_resume(self.repository, self.turn)
                cursor = await self._append_mail(proposed, after=cursor)
            except (ProviderStreamFailed, httpx.TransportError, openai.APIConnectionError) as error:
                failed += 1
                category = "responses_stream_disconnected"
                if isinstance(error, ProviderStreamFailed):
                    category = str(error)
                    proposed.extend(stopped_response(error.output))
                if failed > self.retries or isinstance(error, ProviderStreamFailed) and not error.recoverable:
                    preserved = [message for message in proposed if "collaboration_mail" not in message.additional_kwargs]
                    return ExtendedModelResponse(
                        ModelResponse(result=preserved),
                        Command(update={"collaboration_stream_error": category}),
                    )
                cursor = await self._append_mail(proposed, after=cursor)
            else:
                if self.pausable:
                    await wait_for_root_resume(self.repository, self.turn)
                messages = [self._verified_proposal(message, completed_calls, sample.generation) for message in response.result]
                # A pause can be reached after a completed tool proposal. A
                # supplement received there must be handled before the graph
                # can route that proposal to approval or to a tool.
                if self.pausable and await self.repository.has_same_turn_input(self.turn, cursor):
                    for message in messages:
                        if isinstance(message, AIMessage) and any(
                            call["name"] == "wait_agent" for call in message.tool_calls
                        ):
                            remaining_calls = {
                                call["id"] for call in (*message.tool_calls, *message.invalid_tool_calls)
                                if call.get("id") and call.get("name") != "wait_agent"
                            }
                            message = self._verified_proposal(message, remaining_calls, sample.generation)
                            if not (message.content or message.tool_calls or message.invalid_tool_calls):
                                continue
                        proposed.append(message)
                        if isinstance(message, AIMessage):
                            proposed.extend(
                                ToolMessage(
                                    tool_call_id=call["id"],
                                    content="Superseded before execution.",
                                    status="error",
                                )
                                for call in message.tool_calls if call.get("id")
                            )
                    cursor = await self._append_mail(proposed, after=cursor)
                    continue
                if not any(isinstance(message, AIMessage) and message.tool_calls for message in messages):
                    closed = await self.repository.finish_uncontinued_sampling(self.turn)
                    if not closed:
                        proposed.extend(messages)
                        cursor = await self._append_mail(proposed, after=cursor)
                        continue
                # Keeping the preserved prefix and final proposal in the same
                # response maintains history order under the messages reducer.
                return ExtendedModelResponse(ModelResponse(
                    result=[*proposed, *messages],
                    structured_response=response.structured_response,
                ))

    @staticmethod
    def _verified_proposal(message, completed, generation):
        if not isinstance(message, AIMessage) or not (message.tool_calls or message.invalid_tool_calls):
            return message
        calls = [call for call in message.tool_calls if call.get("id") in completed]
        invalid = [call for call in message.invalid_tool_calls if call.get("id") in completed]
        content = message.content
        if isinstance(content, list):
            content = [block for block in content if not isinstance(block, dict) or (
                block.get("type") != "function_call" or block.get("call_id") in completed
            )]
        return message.model_copy(update={
            "tool_calls": calls, "invalid_tool_calls": invalid, "content": content,
            "response_metadata": {**message.response_metadata, "collaboration_sample": generation},
        })

    @staticmethod
    def _model_context(message):
        meta = message.additional_kwargs
        if not isinstance(message, HumanMessage):
            return message
        mail = meta.get("collaboration_mail")
        if isinstance(mail, dict) and mail.get("kind") not in {"steer", "user_input_reply"}:
            return message.model_copy(update={
                "content": f"Agent {mail['sender']} sent {mail['kind']}\n\n{message.text}",
            })
        if meta.get("collaboration_history"):
            return message.model_copy(update={"content": f"Inherited conversation\n\n{message.text}"})
        return message

    async def _append_mail(self, proposed, *, after: int | None = None) -> int | None:
        batch = await self.repository.assign_pending(self.turn)
        entries = [entry for entry in batch.entries if after is None or entry.sequence > after]
        # User steer is inserted before same-batch teammate mail.
        entries.sort(key=lambda entry: entry.message.kind.value not in {"steer", "user_input_reply"})
        for entry in entries:
            proposed.append(HumanMessage.model_validate({
                key: value for key, value in SubagentService.model_mail(entry).items() if key != "role"
            }))
        return max((entry.sequence for entry in entries), default=after)
