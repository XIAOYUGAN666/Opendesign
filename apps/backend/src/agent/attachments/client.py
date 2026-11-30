"""Bounded, authenticated HTTP access; schemas are generated from the API owner."""

from __future__ import annotations

import hashlib
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError

from src.agent.attachments.contracts_generated import (
    ApiErrorEnvelope,
    AttachmentDirectory,
    AttachmentScope,
    AttachmentView,
    ClaimRequest,
    ExtractionView,
    ScopedClaimRequest,
    ScopedUploadRequest,
    UploadRequest,
)
from src.agent.workspace.environment import ApiServerEnvironment


class AttachmentError(RuntimeError):
    def __init__(self, category: str = "ATTACHMENT_UNAVAILABLE", status_code: int = 503):
        self.category, self.status_code = category, status_code
        super().__init__(category)


class AttachmentClient:
    def __init__(self, environment: ApiServerEnvironment, *, transport=None):
        self.environment, self.transport = environment, transport

    async def _request(self, method, path, *, scope=None, body=None, limit=1024 * 1024):
        params = (
            None
            if scope is None
            else {
                "workspaceId": str(scope.workspace_id),
                "threadId": str(scope.thread_id),
                "workspaceBindingVersion": str(scope.workspace_binding_version),
            }
        )
        try:
            async with httpx.AsyncClient(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(30, connect=2),
            ) as client:
                async with client.stream(
                    method,
                    self.environment.api_server_url + "/api/internal/v1/attachments" + path,
                    params=params,
                    json=body.model_dump(mode="json", by_alias=True) if body else None,
                    headers={
                        "Authorization": "Bearer "
                        + self.environment.api_server_agent_token.get_secret_value()
                    },
                ) as response:
                    data = bytearray()
                    budget = limit if response.is_success else 65536
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > budget:
                            raise AttachmentError("ATTACHMENT_TOO_LARGE", 413)
                        data.extend(chunk)
                    if not response.is_success:
                        try:
                            error = ApiErrorEnvelope.model_validate_json(data).error
                            # Never surface arbitrary server text, paths or credentials.
                            category = error.category
                            if (
                                not category.startswith(
                                    ("ATTACHMENT_", "EXTRACTION_", "WORKSPACE_", "WORKSPACE_BINDING_")
                                )
                                or not category.replace("_", "").isalnum()
                                or len(category) > 80
                            ):
                                category = "ATTACHMENT_UNAVAILABLE"
                        except ValidationError:
                            category = "ATTACHMENT_UNAVAILABLE"
                        raise AttachmentError(category, response.status_code)
                    return bytes(data)
        except httpx.HTTPError:
            raise AttachmentError() from None

    async def _model(self, model: type[BaseModel], method, path, **kwargs):
        data = await self._request(method, path, **kwargs)
        try:
            return model.model_validate_json(data)
        except ValidationError:
            raise AttachmentError("ATTACHMENT_CONTRACT_INVALID") from None

    async def create_upload(self, scope: AttachmentScope, request: UploadRequest) -> AttachmentView:
        return await self._model(
            AttachmentView,
            "POST",
            "/uploads",
            body=ScopedUploadRequest(scope=scope, upload=request),
        )

    async def claim(self, scope: AttachmentScope, request: ClaimRequest) -> AttachmentDirectory:
        return await self._model(
            AttachmentDirectory,
            "POST",
            "/claims",
            body=ScopedClaimRequest(scope=scope, claim=request),
        )

    async def metadata(self, scope: AttachmentScope, attachment_id: UUID) -> AttachmentView:
        view = await self._model(AttachmentView, "GET", f"/{attachment_id}", scope=scope)
        if view.id != attachment_id or view.scope != scope:
            raise AttachmentError("ATTACHMENT_CONTRACT_INVALID")
        return view

    async def directory(self, scope: AttachmentScope) -> AttachmentDirectory:
        result = await self._model(AttachmentDirectory, "GET", "/directory", scope=scope)
        if any(item.scope != scope or item.status != "referenced" for item in result.attachments):
            raise AttachmentError("ATTACHMENT_CONTRACT_INVALID")
        return result

    async def download(
        self, scope: AttachmentScope, attachment_id: UUID, *, limit=50 * 1024 * 1024
    ) -> bytes:
        return await self._request("GET", f"/{attachment_id}/content", scope=scope, limit=limit)

    async def verified_download(self, scope: AttachmentScope, view: AttachmentView) -> bytes:
        data = await self.download(scope, view.id, limit=view.size_bytes)
        if (
            len(data) != view.size_bytes
            or view.sha256 is None
            or hashlib.sha256(data).hexdigest() != view.sha256.root
        ):
            raise AttachmentError("ATTACHMENT_INTEGRITY_FAILED", 409)
        return data

    async def ensure_extraction(
        self, scope: AttachmentScope, attachment_id: UUID
    ) -> ExtractionView:
        return await self._model(
            ExtractionView, "POST", f"/{attachment_id}/extractions", scope=scope
        )

    async def extraction_status(
        self, scope: AttachmentScope, attachment_id: UUID, extraction_id: UUID
    ) -> ExtractionView:
        return await self._model(
            ExtractionView, "GET", f"/{attachment_id}/extractions/{extraction_id}", scope=scope
        )

    async def extraction_content(
        self, scope: AttachmentScope, attachment_id: UUID, extraction_id: UUID
    ) -> bytes:
        return await self._request(
            "GET",
            f"/{attachment_id}/extractions/{extraction_id}/content",
            scope=scope,
            limit=4 * 1024 * 1024,
        )
