from __future__ import annotations

from src.agent.subagents.collaboration.tasks import SampleKey, TaskRepository, TurnKey

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from langchain_core.messages import ToolMessage
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.agent.approvals.audit import AuditRecorder
from src.agent.tools.client import WebToolError
from src.agent.approvals.types import (
    ActionIdentity,
    NormalizedAction,
    canonical_hash,
)
from src.agent.tools.errors import ToolErrorArtifactV1
from src.agent.tools.user_input_contract import WAIT_TOOL

ATTEMPT_NAMESPACE = ("approval", "execution-attempts")


class ExecutionGateError(RuntimeError):
    def __init__(self, category: str, diagnostic: ToolErrorArtifactV1 | None = None) -> None:
        super().__init__(category)
        self.category = category
        self.diagnostic = diagnostic


class ExecutionPermit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    permit_id: UUID
    identity: dict[str, object]
    normalized_action_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def issue(cls, *, permit_id: UUID, identity: ActionIdentity) -> "ExecutionPermit":
        return cls(
            permit_id=permit_id,
            identity=identity.storage_value(),
            normalized_action_hash=identity.normalized_action_hash,
        )

    def matches(self, identity: ActionIdentity) -> bool:
        return (
            self.normalized_action_hash == identity.normalized_action_hash
            and self.identity == identity.storage_value()
        )


class ExecutionAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    attempt_key: str = Field(alias="attemptKey", pattern=r"^[0-9a-f]{64}$")
    identity: dict[str, object]
    permit_id: UUID = Field(alias="permitId")
    state: Literal["claimed", "completed", "unknown"]
    claimed_at: datetime = Field(alias="claimedAt")
    completed_at: datetime | None = Field(default=None, alias="completedAt")
    result_status: Literal["succeeded", "tool_error"] | None = Field(
        default=None, alias="resultStatus"
    )

    def storage_value(self) -> dict[str, object]:
        return {
            "schemaVersion": self.schema_version,
            "attemptKey": self.attempt_key,
            "identity": self.identity,
            "permitId": str(self.permit_id),
            "state": self.state,
            "claimedAt": self.claimed_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "completedAt": (
                None
                if self.completed_at is None
                else self.completed_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
            ),
            "resultStatus": self.result_status,
        }


def attempt_key(identity: ActionIdentity) -> str:
    return canonical_hash(identity.storage_value())


class ExecutionAttemptRepository:
    """Accepted single-worker Store claim boundary for non-idempotent tool dispatch."""

    _locks: dict[str, asyncio.Lock] = {}

    def __init__(self, store: Any) -> None:
        self._store = store

    @staticmethod
    def _key(identity: ActionIdentity) -> str:
        return attempt_key(identity)

    async def _get(self, identity: ActionIdentity) -> ExecutionAttempt | None:
        try:
            item = await self._store.aget(ATTEMPT_NAMESPACE + (identity.thread_id,), self._key(identity))
        except Exception as error:
            raise ExecutionGateError("EXECUTION_ATTEMPT_UNAVAILABLE") from error
        if item is None:
            return None
        try:
            return ExecutionAttempt.model_validate(item.value)
        except Exception as error:
            raise ExecutionGateError("EXECUTION_ATTEMPT_UNAVAILABLE") from error

    async def _put(self, identity: ActionIdentity, attempt: ExecutionAttempt) -> None:
        try:
            await self._store.aput(
                ATTEMPT_NAMESPACE + (identity.thread_id,),
                self._key(identity),
                attempt.storage_value(),
                index=False,
            )
        except Exception as error:
            raise ExecutionGateError("EXECUTION_ATTEMPT_UNAVAILABLE") from error

    async def claim(self, *, identity: ActionIdentity, permit_id: UUID) -> ExecutionAttempt:
        key = self._key(identity)
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            existing = await self._get(identity)
            if existing is not None:
                raise ExecutionGateError("EXECUTION_RESULT_UNKNOWN")
            attempt = ExecutionAttempt(
                attempt_key=key,
                identity=identity.storage_value(),
                permit_id=permit_id,
                state="claimed",
                claimed_at=datetime.now(UTC),
            )
            await self._put(identity, attempt)
            return attempt

    async def complete(
        self,
        *,
        identity: ActionIdentity,
        attempt: ExecutionAttempt,
        result_status: Literal["succeeded", "tool_error"],
    ) -> None:
        if attempt.state != "claimed":
            raise ExecutionGateError("EXECUTION_RESULT_UNKNOWN")
        completed = attempt.model_copy(
            update={
                "state": "completed",
                "completed_at": datetime.now(UTC),
                "result_status": result_status,
            }
        )
        await self._put(identity, completed)

    async def mark_unknown(self, *, identity: ActionIdentity, attempt: ExecutionAttempt) -> None:
        unknown = attempt.model_copy(update={"state": "unknown"})
        try:
            await self._put(identity, unknown)
        except ExecutionGateError:
            return


class ExecutionGate:
    def __init__(self, repository: ExecutionAttemptRepository, audit: AuditRecorder | None = None) -> None:
        self._repository = repository
        self._audit = audit or AuditRecorder()

    @property
    def audit(self) -> AuditRecorder:
        return self._audit

    async def dispatch(
        self,
        *,
        action: NormalizedAction,
        identity: ActionIdentity,
        permit: ExecutionPermit,
        handler: Callable[[], Awaitable[Any]],
        collaboration: tuple[TaskRepository, SampleKey] | None = None,
        native: bool = False,
    ) -> Any:
        if action.normalized_action_hash != identity.normalized_action_hash or not permit.matches(identity):
            self._audit.record(identity=identity, route="deny", status="blocked", reason_code="PERMIT_INVALID")
            raise ExecutionGateError("PERMISSION_PERMIT_INVALID")
        if collaboration is not None:
            journal, sample = collaboration
            if (str(sample.turn.thread_id), str(sample.turn.logical_turn_id)) != (
                identity.thread_id, identity.logical_run_id,
            ):
                raise ExecutionGateError("PERMISSION_PERMIT_INVALID")
            action_key = None
            if action.risk != "read_only":
                action_key = canonical_hash({
                    "workspace": identity.workspace_id, "binding": identity.workspace_binding_version,
                    "action": identity.normalized_action_hash,
                })
            receipt = identity.storage_value() if action_key is not None else None
            admitted = await journal.admit_tool(
                sample, identity.tool_call_id, action_key=action_key, receipt_identity=receipt,
            )
            if admitted == "result_unknown" and action_key is not None:
                if await self._reconcile_previous(journal, sample, action_key):
                    admitted = await journal.admit_tool(
                        sample, identity.tool_call_id, action_key=action_key, receipt_identity=receipt,
                    )
            # LangGraph starts the waiting tool again to return the interrupt response.
            resuming_wait = (
                admitted == "already_admitted"
                and action.kind == "internal"
                and action.tool_name == WAIT_TOOL
                and action_key is None
            )
            if admitted != "admitted" and not resuming_wait and not (native and admitted == "already_admitted"):
                reason = "TOOL_SUPERSEDED" if admitted == "superseded" else "EXECUTION_RESULT_UNKNOWN"
                self._audit.record(identity=identity, route="deny", status="blocked", reason_code=reason)
                raise ExecutionGateError(reason)
        if native:
            # The runner claims the same ActionIdentity durably. Let a resumed
            # graph call recover that record rather than claim a second attempt.
            result = await handler()
            if collaboration is not None:
                await journal.complete_tool(sample.turn, identity.tool_call_id)
            self._audit.record(identity=identity, route="allow", status="completed", reason_code="NATIVE_RECEIPT")
            return result
        if action.kind not in {"file_write", "execute", "mcp", "web_read"}:
            result = await handler()
            self._audit.record(identity=identity, route="allow", status="completed", reason_code="READ_ONLY")
            return result
        attempt = await self._repository.claim(identity=identity, permit_id=permit.permit_id)
        self._audit.record(identity=identity, route="allow", status="claimed", reason_code="SIDE_EFFECT")
        try:
            try:
                result = await handler()
            except WebToolError as error:
                if action.kind != "web_read" or error.outcome == "unknown":
                    await self._repository.mark_unknown(identity=identity, attempt=attempt)
                    self._audit.record(identity=identity, route="allow", status="unknown", reason_code=error.category)
                else:
                    try:
                        await self._repository.complete(identity=identity, attempt=attempt, result_status="tool_error")
                    except ExecutionGateError:
                        await self._repository.mark_unknown(identity=identity, attempt=attempt)
                        self._audit.record(identity=identity, route="allow", status="unknown", reason_code=error.category)
                        raise WebToolError(error.category, "unknown") from error
                    self._audit.record(identity=identity, route="allow", status="completed", reason_code=error.category)
                # The safe provider category and unknown dispatch fact travel together.
                raise
            except asyncio.CancelledError:
                raise
            except BaseException as error:
                await self._repository.mark_unknown(identity=identity, attempt=attempt)
                self._audit.record(identity=identity, route="allow", status="unknown", reason_code="HANDLER_EXCEPTION")
                raise ExecutionGateError("EXECUTION_RESULT_UNKNOWN") from error
            status: Literal["succeeded", "tool_error"] = (
                "tool_error" if isinstance(result, ToolMessage) and result.status == "error" else "succeeded"
            )
            try:
                await self._repository.complete(identity=identity, attempt=attempt, result_status=status)
            except ExecutionGateError as error:
                await self._repository.mark_unknown(identity=identity, attempt=attempt)
                self._audit.record(identity=identity, route="allow", status="unknown", reason_code="COMPLETION_UNAVAILABLE")
                diagnostic = None
                if status == "tool_error" and isinstance(result.artifact, dict) and result.artifact.get("kind") == "tool-error":
                    try:
                        diagnostic = ToolErrorArtifactV1.model_validate(result.artifact).model_copy(
                            update={"outcome": "unknown"},
                        )
                    except ValidationError:
                        pass
                raise ExecutionGateError("EXECUTION_RESULT_UNKNOWN", diagnostic) from error
            if collaboration is not None:
                await journal.complete_tool(sample.turn, identity.tool_call_id)
            self._audit.record(identity=identity, route="allow", status="completed", reason_code=status)
            return result
        except asyncio.CancelledError:
            # Cancellation can interrupt the provider or any post-claim Store
            # finalization. Retain one cleanup path around the whole phase.
            await self._repository.mark_unknown(identity=identity, attempt=attempt)
            self._audit.record(identity=identity, route="allow", status="unknown", reason_code="CANCELLED")
            raise

    async def _reconcile_previous(self, journal, sample, action_key):
        receipt = await journal.unsettled_action(sample, action_key)
        if receipt is None:
            return False
        original = ActionIdentity.from_storage(receipt)
        attempt = await self._repository._get(original)
        if attempt is None or attempt.state != "completed":
            return False
        turn = TurnKey(UUID(original.thread_id), UUID(original.logical_run_id))
        await journal.complete_tool(turn, original.tool_call_id)
        return True
