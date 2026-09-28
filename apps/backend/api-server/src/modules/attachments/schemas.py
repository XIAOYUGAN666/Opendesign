from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class AttachmentSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", str_strip_whitespace=True
    )


class AttachmentScope(AttachmentSchema):
    # Tokens rotate every Host lifetime; this single-user installation's owner does not.
    principal: Literal["local-user"] = "local-user"
    workspace_id: UUID
    workspace_binding_version: int = Field(ge=1)
    thread_id: UUID


class AttachmentPolicy(AttachmentSchema):
    max_files_per_message: int = Field(default=10, ge=1)
    max_file_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    max_message_bytes: int = Field(default=100 * 1024 * 1024, ge=1)
    unsealed_ttl_seconds: int = Field(default=86400, ge=1)


class UploadRequest(AttachmentSchema):
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(default="application/octet-stream", min_length=1, max_length=127)

    @field_validator("filename")
    @classmethod
    def safe_display_name(cls, value: str) -> str:
        value = re.sub(r'[\x00-\x1f\x7f/\\:<>"|?*]', "_", value).strip(" .")
        if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", value.split(".")[0], re.IGNORECASE):
            value = "_" + value
        return value or "file"


AttachmentStatus = Literal["uploading", "ready", "sealed", "referenced", "failed", "cancelled"]
ExtractionStatus = Literal[
    "not_requested", "pending", "running", "ready", "empty", "failed", "unsupported"
]


class ExtractionView(AttachmentSchema):
    attachment_id: UUID
    extraction_id: UUID | None = None
    status: ExtractionStatus = "not_requested"
    path: str | None = None
    error_category: str | None = None
    limitations: list[str] = Field(default_factory=list)


class AttachmentView(AttachmentSchema):
    id: UUID
    scope: AttachmentScope
    filename: str
    mime_type: str
    size_bytes: int = Field(ge=0)
    sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    status: AttachmentStatus
    path: str
    extraction: ExtractionView


class ClaimRequest(AttachmentSchema):
    message_id: str = Field(min_length=1, max_length=255)
    attachment_ids: list[UUID]


class ScopedUploadRequest(AttachmentSchema):
    scope: AttachmentScope
    upload: UploadRequest


class ScopedClaimRequest(AttachmentSchema):
    scope: AttachmentScope
    claim: ClaimRequest


class AttachmentDirectory(AttachmentSchema):
    attachments: list[AttachmentView]
    policy: AttachmentPolicy
