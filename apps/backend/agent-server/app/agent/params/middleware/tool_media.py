from __future__ import annotations

import copy
import logging
from collections.abc import Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from app.agent.params.middleware.runtime.context import coerce_runtime_context
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model
from app.agent.params.model.selection import resolve_model_selection
from app.attachments.media_limits import (
    MediaLimitViolation,
    check_media_limits,
    image_payloads,
    media_limits,
)
from app.attachments.media_results import MediaDeliveryArtifactV1, MediaDeliveryFailure
from app.attachments.model_capabilities import model_capabilities


def _media_failures(message: ToolMessage, model) -> tuple[MediaLimitViolation, ...]:
    if not isinstance(message.content, list):
        return ()

    capabilities = model_capabilities(model)
    images = image_payloads(message.content)
    failures: list[MediaLimitViolation] = []
    if images and not capabilities.tool_images:
        failures.extend(
            MediaLimitViolation(
                "unsupported_media",
                image.media_index,
                "The selected model does not support images returned by tools; this image was not sent.",
            )
            for image in images
        )
    elif images:
        failures.extend(
            check_media_limits(message.content, limits=media_limits(model))
        )

    if not capabilities.tool_pdf:
        failures.extend(
            MediaLimitViolation(
                "unsupported_media",
                index,
                "The selected model does not support PDF files returned by tools; this file was not sent.",
            )
            for index, block in enumerate(message.content)
            if isinstance(block, dict)
            and block.get("type") == "file"
            and block.get("mime_type", block.get("mimeType")) == "application/pdf"
        )
    return tuple(failures)


def _project_content(
    content: list, failures: tuple[MediaLimitViolation, ...]
) -> list:
    messages = {failure.media_index: failure.safe_message for failure in failures}
    return [
        (
            {"type": "text", "text": messages[index]}
            if index in messages
            else copy.deepcopy(block)
        )
        for index, block in enumerate(content)
    ]


def project_tool_media(message: ToolMessage, *, model) -> tuple[ToolMessage, tuple[MediaLimitViolation, ...]]:
    """Return a model-only message copy with unsupported tool media replaced by facts."""
    failures = _media_failures(message, model)
    if not failures or not isinstance(message.content, list):
        return message, failures
    return (
        message.model_copy(update={"content": _project_content(message.content, failures)}),
        failures,
    )


class ToolMediaMiddleware(AgentMiddleware):
    def __init__(self, model_environment: ModelEnvironment) -> None:
        self.model_environment = model_environment
        self.logger = logging.getLogger(__name__)

    async def awrap_tool_call(self, request, handler):
        result = await handler(request)
        if isinstance(result, Command) or not isinstance(result, ToolMessage):
            return result
        if not isinstance(result.content, list):
            return result

        runtime_context = coerce_runtime_context(request.runtime.context)
        selection = resolve_model_selection(runtime_context, self.logger)
        model = create_model(selection.model, self.model_environment)
        projected, violations = project_tool_media(result, model=model)
        if not violations:
            return result

        artifact = MediaDeliveryArtifactV1(
            kind="media-delivery",
            version=1,
            phase="tool_media_delivery",
            original_content=copy.deepcopy(result.content),
            original_artifact=copy.deepcopy(result.artifact),
            failures=[
                MediaDeliveryFailure(
                    code=violation.code,
                    media_index=violation.media_index,
                    safe_message=violation.safe_message,
                )
                for violation in violations
            ],
        )
        return projected.model_copy(
            update={
                "artifact": artifact.model_dump(mode="json"),
                "status": "error",
            }
        )

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        messages = []
        for message in request.messages:
            if not isinstance(message, ToolMessage):
                messages.append(message)
                continue
            projected, _ = project_tool_media(message, model=request.model)
            messages.append(projected)
        return await handler(request.override(messages=messages))
