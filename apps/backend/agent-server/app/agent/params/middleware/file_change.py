"""Versioned per-call presentation evidence; never model-facing content."""

from typing import Annotated, Any, Literal
from contextvars import ContextVar
import posixpath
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
from app.workspace_runtime.filesystem.file_capture import (
    capture_file_snapshot,
    verify_edit,
)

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


class FileChangeIdentity(FileCallIdentity):
    sandbox_generation: int = Field(ge=1)


class FileChangeBase(EvidenceModel):
    identity: FileChangeIdentity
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


async def capture_mutation(*, session, path, operation, invoke, expected_input):
    scope = _CAPTURE.get()
    if (
        scope is None
        or posixpath.normpath(path) != path
        or not path.startswith("/workspace/")
    ):
        return await invoke()
    try:
        identity = FileChangeIdentity(
            **scope.identity.model_dump(),
            sandbox_generation=session.managed.record.generation,
        )
        FileChangeBase(identity=identity, operation=operation, virtual_path=path)
    except (ValueError, TypeError):
        return await invoke()
    reason = None
    before = None
    try:
        before = await capture_file_snapshot(session.managed.sandbox, path)
    except Exception:
        reason = "capture_failed"
    result = (
        await invoke()
    )  # Mutation exceptions/cancellation belong to the original gate.
    if result.error:
        return result
    try:
        after = await capture_file_snapshot(session.managed.sandbox, path)
        reason = (
            reason or (before.reason if before else "capture_failed") or after.reason
        )
        if not reason:
            if after.data is None:
                reason = "evidence_conflict"
            elif operation == "edit":
                if (
                    before.data is None
                    or before.identity[:3] != after.identity[:3]
                    or not verify_edit(
                        before.data,
                        after.data,
                        expected_input["old_string"],
                        expected_input["new_string"],
                        expected_input["replace_all"],
                        result.occurrences,
                    )
                ):
                    reason = "evidence_conflict"
            elif not before.missing or after.data != expected_input["content"].encode(
                "utf-8"
            ):
                reason = "evidence_conflict"
        if not reason:
            scope.record = AvailableFileChange(
                identity=identity,
                operation=operation,
                virtual_path=path,
                before_text=None if before.missing else before.data.decode("utf-8"),
                after_text=after.data.decode("utf-8"),
                occurrences=getattr(result, "occurrences", None),
            )
            return result
    except Exception:
        reason = "capture_failed"
    scope.record = UnavailableFileChange(
        identity=identity, operation=operation, virtual_path=path, reason=reason
    )
    return result


class FileChangeMiddleware(AgentMiddleware):
    async def awrap_tool_call(self, request, handler):
        call = request.tool_call
        if call.get("name") not in {"edit_file", "write_file"}:
            return await handler(request)
        from app.agent.params.middleware.run_activity import (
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
