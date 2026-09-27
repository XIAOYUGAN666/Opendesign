from collections.abc import Callable, Coroutine, Iterator
from typing import Annotated, Any, BinaryIO
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.routing import APIRoute
from starlette.types import Message

from src.infrastructure.auth.principals import require_public_principal
from src.interfaces.api.dependencies import get_attachment_service
from src.modules.attachments.schemas import AttachmentPolicy, AttachmentView
from src.modules.attachments.service import AttachmentService


class BoundedUploadRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def bounded(request: Request) -> Response:
            if request.method != "PUT":
                return await handler(request)
            limit = request.app.state.attachment_settings.attachment_max_file_bytes + 65536
            received = 0
            receive = request.receive

            async def bounded_receive() -> Message:
                nonlocal received
                message = await receive()
                if message["type"] == "http.request":
                    received += len(message.get("body", b""))
                    if received > limit:
                        raise HTTPException(status_code=413, detail="ATTACHMENT_TOO_LARGE")
                return message

            return await handler(Request(request.scope, receive=bounded_receive))

        return bounded


router = APIRouter(
    prefix="/attachments",
    tags=["attachments"],
    dependencies=[Depends(require_public_principal)],
    route_class=BoundedUploadRoute,
)
Service = Annotated[AttachmentService, Depends(get_attachment_service)]


def content_response(view: AttachmentView, stream: BinaryIO) -> StreamingResponse:
    def chunks() -> Iterator[bytes]:
        with stream:
            while chunk := stream.read(65536):
                yield chunk

    return StreamingResponse(
        chunks(),
        media_type=view.mime_type,
        headers={
            "Content-Disposition": f"attachment; filename*=utf-8''{quote(view.filename, safe='')}",
            "Content-Length": str(view.size_bytes),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/policy", response_model=AttachmentPolicy)
async def policy(service: Service) -> AttachmentPolicy:
    return service.policy


@router.get("/{attachment_id}", response_model=AttachmentView)
async def metadata(attachment_id: UUID, service: Service) -> AttachmentView:
    return await service.get(attachment_id)


@router.put("/{attachment_id}/content", response_model=AttachmentView)
async def upload(attachment_id: UUID, file: UploadFile, service: Service) -> AttachmentView:
    try:
        return await service.finalize(attachment_id, file.file)
    finally:
        await file.close()


@router.get("/{attachment_id}/content")
async def content(attachment_id: UUID, service: Service) -> StreamingResponse:
    return content_response(*(await service.open_content(attachment_id)))


@router.post("/{attachment_id}/seal", response_model=AttachmentView)
async def seal(attachment_id: UUID, service: Service) -> AttachmentView:
    return await service.seal(attachment_id)


@router.delete("/{attachment_id}", status_code=204)
async def remove(attachment_id: UUID, service: Service) -> Response:
    await service.remove(attachment_id)
    return Response(status_code=204)
