"""Versioned per-call presentation evidence; never model-facing content."""

from typing import Annotated, Any, Literal
from contextvars import ContextVar
import posixpath
from pathlib import PureWindowsPath
from uuid import UUID

from langchain_core.messages import ToolMessage
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    model_validator,
    field_validator,
    ValidationError,
)
from pydantic.alias_generators import to_camel
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage

SNAPSHOT_MAX_BYTES = 256 * 1024
FILE_CHANGE_MAX_BYTES = 1024 * 1024


class EvidenceModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, alias_generator=to_camel, populate_by_name=True
    )


class FileCallIdentity(EvidenceModel):
    thread_id: UUID
    logical_run_id: UUID
    branch_checkpoint_id: str | None = Field(max_length=128)
    task_tool_call_id: str | None = Field(max_length=512)
    source_message_id: str = Field(min_length=1, max_length=512)
    tool_call_id: str = Field(min_length=1, max_length=512)


class FileChangeBase(EvidenceModel):
    identity: FileCallIdentity
    operation: Literal["edit", "write"]
    virtual_path: str = Field(pattern=r"^/workspace/", max_length=1024)

    @field_validator("virtual_path")
    @classmethod
    def public_virtual_path(cls, value):
        if (
            posixpath.normpath(value) != value
            or any(part in {".", ".."} for part in value.split("/"))
            or "\\" in value
            or "\x00" in value
        ):
            raise ValueError("non-canonical evidence path")
        return value


class AvailableFileChange(FileChangeBase):
    evidence: Literal["available"] = "available"
    before_text: str | None
    after_text: str
    occurrences: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def bounded_snapshots(self):
        if self.before_text is None and self.operation != "write":
            raise ValueError("only verified creation may have no before image")
        for text in (self.before_text, self.after_text):
            if text is not None and len(text.encode("utf-8")) > SNAPSHOT_MAX_BYTES:
                raise ValueError("snapshot too large")
        return self


class UnavailableFileChange(FileChangeBase):
    evidence: Literal["unavailable"] = "unavailable"
    reason: Literal[
        "capture_failed", "evidence_conflict", "too_large", "unsupported", "not_public"
    ]


FileChangeRecordV1 = Annotated[
    AvailableFileChange | UnavailableFileChange, Field(discriminator="evidence")
]
_RECORD = TypeAdapter(FileChangeRecordV1)


class FileChangeArtifactV1(EvidenceModel):
    kind: Literal["file-change"] = "file-change"
    version: Literal[1] = 1
    file_change: FileChangeRecordV1
    original_artifact: Any = None


def attach_file_change(
    message: ToolMessage, record: FileChangeRecordV1 | dict
) -> ToolMessage:
    value = _RECORD.validate_python(record)
    if value.identity.tool_call_id != message.tool_call_id:
        raise ValueError("file change call identity mismatch")
    if len(_RECORD.dump_json(value, by_alias=True)) > FILE_CHANGE_MAX_BYTES:
        value = UnavailableFileChange(
            identity=value.identity,
            operation=value.operation,
            virtual_path=value.virtual_path,
            reason="too_large",
        )
    artifact = FileChangeArtifactV1(
        file_change=value, original_artifact=message.artifact
    )
    return message.model_copy(
        update={
            "artifact": artifact.model_dump(
                mode="json", by_alias=True, exclude_none=False
            )
        }
    )


_CAPTURE: ContextVar["FileCaptureScope | None"] = ContextVar(
    "file_change_capture", default=None
)


class FileCaptureScope:
    def __init__(self, identity: FileCallIdentity):
        self.identity = identity
        self.record = None

    def __enter__(self):
        self.token = _CAPTURE.set(self)
        return self

    def __exit__(self, *_):
        _CAPTURE.reset(self.token)


class NativeMutationEvidence(EvidenceModel):
    occurrences: int | None
    before_text: str | None
    after_text: str | None


def record_native_file_change(
    path: str, operation: Literal["write", "edit"], evidence: NativeMutationEvidence
) -> None:
    scope = _CAPTURE.get()
    path = path.removeprefix("/workspace/")
    if scope is None or not path or PureWindowsPath(path).drive or path.startswith(("/", "\\")):
        return
    virtual_path = f"/workspace/{path}"
    try:
        if evidence.after_text is None:
            scope.record = UnavailableFileChange(
                identity=scope.identity,
                operation=operation,
                virtual_path=virtual_path,
                reason="too_large",
            )
        else:
            scope.record = AvailableFileChange(
                identity=scope.identity,
                operation=operation,
                virtual_path=virtual_path,
                before_text=evidence.before_text,
                after_text=evidence.after_text,
                occurrences=evidence.occurrences,
            )
    except ValidationError:
        return  # Evidence availability does not affect the native receipt.


class FileChangeMiddleware(AgentMiddleware):
    async def awrap_tool_call(self, request, handler):
        call = request.tool_call
        if call.get("name") not in {"edit_file", "write_file"}:
            return await handler(request)
        from src.agent.middleware.run_activity import (
            SourceActivityRecord,
            current_activity_task_id,
        )

        source_ids = [
            m.id
            for m in request.state.get("messages", [])
            if isinstance(m, AIMessage)
            and any(c.get("id") == call.get("id") for c in m.tool_calls)
        ]
        candidates = []
        for item in request.state.get("ui", []):
            if item.get("name") != "run_activity":
                continue
            props = item.get("props", {})
            if (
                props.get("recordKind") != "source"
                or props.get("sourceMessageId") not in source_ids
            ):
                continue
            try:
                source = SourceActivityRecord.model_validate(props)
            except ValidationError:
                continue  # Display facts never grant or prevent tool execution.
            if source.task_tool_call_id == current_activity_task_id():
                candidates.append(source)
        if len(candidates) != 1:
            return await handler(request)
        source = candidates[0]
        identity = FileCallIdentity(
            thread_id=source.thread_id,
            logical_run_id=source.logical_run_id,
            branch_checkpoint_id=source.branch_checkpoint_id,
            task_tool_call_id=source.task_tool_call_id,
            source_message_id=source.source_message_id,
            tool_call_id=call["id"],
        )
        with FileCaptureScope(identity) as capture:
            result = await handler(request)
        if (
            isinstance(result, ToolMessage)
            and result.status != "error"
            and capture.record is not None
        ):
            try:
                return attach_file_change(result, capture.record)
            except (ValueError, TypeError):
                pass  # Evidence failure never replays or changes an executed tool.
        return result
