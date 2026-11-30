"""UI upload intents are resolved against the authoritative LangGraph Thread."""

import os
from secrets import compare_digest
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, TypeAdapter
from src.agent.models.types import ModelId
from src.agent.models.catalog import BOOTSTRAP_MODEL_ID
from src.agent.models.factory import create_model
from src.agent.models.environment import load_model_environment
from src.agent.attachments.model_capabilities import model_capabilities
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.agent.attachments.client import AttachmentClient, AttachmentError
from src.agent.attachments.contracts_generated import UploadRequest
from src.agent.attachments.scope import resolve_attachment_scope
from src.interfaces.langgraph.route_auth import bearer_token, has_expected_control_host
from src.agent.workspace.environment import load_api_server_environment


class UploadIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    thread_id: UUID = Field(alias="threadId")
    upload: UploadRequest


class AttachmentCapabilities(BaseModel):
    model_config = ConfigDict(extra="forbid")
    direct_images: bool = False
    direct_pdf: bool = False
    originals: bool = True
    text_extraction: bool = True
    reason: str = "Model and endpoint capability must be verified before direct media use."


def _authorize(request):
    if (
        not has_expected_control_host(request)
        or len(request.headers.getlist("host")) != 1
        or len(request.headers.getlist("authorization")) != 1
    ):
        return JSONResponse({"error": {"category": "ATTACHMENT_INVALID_REQUEST"}}, 400)
    expected = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
    if not expected or not compare_digest(
        bearer_token(request.headers.get("authorization")), expected
    ):
        return JSONResponse({"error": {"category": "ATTACHMENT_FORBIDDEN"}}, 403)


async def create_upload(request: Request):
    if (denied := _authorize(request)) is not None:
        return denied
    try:
        if request.url.query:
            raise ValueError()
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > 8192:
                raise AttachmentError("ATTACHMENT_TOO_LARGE", 413)
            data.extend(chunk)
        intent = UploadIntent.model_validate_json(data)
        scope = await resolve_attachment_scope(intent.thread_id)
        result = await AttachmentClient(load_api_server_environment(os.environ)).create_upload(
            scope, intent.upload
        )
        return JSONResponse(result.model_dump(mode="json", by_alias=True), 201)
    except (ValueError, ValidationError):
        return JSONResponse({"error": {"category": "ATTACHMENT_INVALID_REQUEST"}}, 422)
    except AttachmentError as error:
        return JSONResponse({"error": {"category": error.category}}, error.status_code)
    except RuntimeError:
        return JSONResponse({"error": {"category": "ATTACHMENT_SCOPE_UNAVAILABLE"}}, 503)


async def capabilities(request: Request):
    if (denied := _authorize(request)) is not None:
        return denied
    try:
        if "threadId" not in request.query_params or set(request.query_params) - {
            "threadId",
            "model",
        }:
            raise ValueError()
        await resolve_attachment_scope(UUID(request.query_params["threadId"]))
        selected = TypeAdapter(ModelId).validate_python(
            request.query_params.get("model", BOOTSTRAP_MODEL_ID)
        )
        media = model_capabilities(create_model(selected, load_model_environment()))
        return JSONResponse(
            AttachmentCapabilities(
                direct_images=media.images,
                direct_pdf=media.pdf,
                reason="Direct media uses the selected model's official profile and endpoint; request budgets still apply.",
            ).model_dump()
        )
    except ValueError:
        return JSONResponse({"error": {"category": "ATTACHMENT_INVALID_REQUEST"}}, 422)
    except RuntimeError:
        return JSONResponse({"error": {"category": "ATTACHMENT_SCOPE_UNAVAILABLE"}}, 503)


routes = [
    Route("/attachments/uploads", create_upload, methods=["POST"]),
    Route("/attachments/capabilities", capabilities, methods=["GET"]),
]
