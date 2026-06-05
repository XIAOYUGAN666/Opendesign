from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import Any, Callable, Literal, Mapping

from app.agent.runtime.task_system import AgentTaskStore

TeamMemberStatus = Literal["active", "idle", "completed", "failed"]
TeamProtocolType = Literal["shutdown", "plan_approval", "permission_approval"]
TeamProtocolStatus = Literal["pending", "approved", "rejected"]
_TEAM_IDLE_PROTOCOL_MESSAGE_TYPES = frozenset(
    {"shutdown_request", "plan_approval_response", "permission_approval_response"}
)


@dataclass(frozen=True, slots=True)
class TeamMember:
    thread_id: str
    name: str
    role: str
    prompt: str
    status: TeamMemberStatus
    created_at: str
    updated_at: str
    error: str

    def to_dict(self) -> dict[str, str]:
        return {
            "thread_id": self.thread_id,
            "name": self.name,
            "role": self.role,
            "prompt": self.prompt,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class TeamMessage:
    id: str
    thread_id: str
    from_agent: str
    to_agent: str
    content: str
    msg_type: str
    created_at: str
    consumed_at: str | None
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "content": self.content,
            "msg_type": self.msg_type,
            "created_at": self.created_at,
            "consumed_at": self.consumed_at,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class TeamMemberResult:
    ok: bool
    status: str
    member: TeamMember | None = None
    message: str = ""


@dataclass(frozen=True, slots=True)
class TeamProtocolRequest:
    thread_id: str
    request_id: str
    protocol_type: TeamProtocolType
    sender: str
    target: str
    status: TeamProtocolStatus
    payload: str
    response_content: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, str]:
        return {
            "thread_id": self.thread_id,
            "request_id": self.request_id,
            "type": self.protocol_type,
            "protocol_type": self.protocol_type,
            "sender": self.sender,
            "target": self.target,
            "status": self.status,
            "payload": self.payload,
            "response_content": self.response_content,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True, slots=True)
class TeamProtocolResult:
    ok: bool
    status: str
    request: TeamProtocolRequest | None = None
    message: str = ""


@dataclass(frozen=True, slots=True)
class TeamIdleStepResult:
    processed: int
    should_stop: bool


@dataclass(frozen=True, slots=True)
class TeamPermissionGateResult:
    ok: bool
    status: str
    request: TeamProtocolRequest | None = None
    output: Any = None
    message: str = ""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _new_message_id() -> str:
    return f"team_msg_{time.time_ns()}_{uuid.uuid4().hex[:8]}"


def _new_request_id() -> str:
    return f"team_req_{time.time_ns()}_{uuid.uuid4().hex[:8]}"


def _clean_required(value: str, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        msg = f"{field_name} must not be empty"
        raise ValueError(msg)
    return text


class AgentTeamStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        self._setup(conn)
        return conn

    def _setup(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS team_members (
              thread_id TEXT NOT NULL,
              name TEXT NOT NULL,
              role TEXT NOT NULL,
              prompt TEXT NOT NULL,
              status TEXT NOT NULL,
              error TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              PRIMARY KEY (thread_id, name)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS team_messages (
              id TEXT PRIMARY KEY,
              thread_id TEXT NOT NULL,
              from_agent TEXT NOT NULL,
              to_agent TEXT NOT NULL,
              content TEXT NOT NULL,
              msg_type TEXT NOT NULL,
              created_at TEXT NOT NULL,
              consumed_at TEXT,
              metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )
        self._ensure_column(
            conn,
            "team_messages",
            "metadata_json",
            "TEXT NOT NULL DEFAULT '{}'",
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS team_protocol_requests (
              thread_id TEXT NOT NULL,
              request_id TEXT NOT NULL,
              protocol_type TEXT NOT NULL,
              sender TEXT NOT NULL,
              target TEXT NOT NULL,
              status TEXT NOT NULL,
              payload TEXT NOT NULL,
              response_content TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              PRIMARY KEY (thread_id, request_id)
            )
            """
        )

    def _ensure_column(
        self,
        conn: sqlite3.Connection,
        table_name: str,
        column_name: str,
        column_definition: str,
    ) -> None:
        columns = {
            str(row["name"])
            for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        if column_name not in columns:
            conn.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}"
            )

    def register_member(
        self,
        *,
        thread_id: str,
        name: str,
        role: str,
        prompt: str,
    ) -> TeamMember:
        result = self.try_register_member(
            thread_id=thread_id,
            name=name,
            role=role,
            prompt=prompt,
        )
        if result.member is None:
            raise RuntimeError(result.message or "Unable to register team member")
        return result.member

    def try_register_member(
        self,
        *,
        thread_id: str,
        name: str,
        role: str,
        prompt: str,
    ) -> TeamMemberResult:
        clean_thread_id = _clean_required(thread_id, "thread_id")
        clean_name = _clean_required(name, "name")
        clean_role = _clean_required(role, "role")
        clean_prompt = _clean_required(prompt, "prompt")

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = self._get_member_conn(conn, clean_thread_id, clean_name)
            if existing is not None and existing.status in {"active", "idle"}:
                return TeamMemberResult(
                    ok=False,
                    status="already_exists",
                    member=existing,
                    message=f"Teammate '{clean_name}' already exists",
                )

            now = _utc_now()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO team_members (
                      thread_id, name, role, prompt, status, error,
                      created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_thread_id,
                        clean_name,
                        clean_role,
                        clean_prompt,
                        "active",
                        "",
                        now,
                        now,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE team_members
                    SET role = ?, prompt = ?, status = ?, error = ?, updated_at = ?
                    WHERE thread_id = ? AND name = ?
                    """,
                    (
                        clean_role,
                        clean_prompt,
                        "active",
                        "",
                        now,
                        clean_thread_id,
                        clean_name,
                    ),
                )
            member = self._get_member_conn(conn, clean_thread_id, clean_name)

        return TeamMemberResult(
            ok=True,
            status="created",
            member=member,
            message=f"Teammate '{clean_name}' registered as {clean_role}",
        )

    def mark_member(
        self,
        *,
        thread_id: str,
        name: str,
        status: TeamMemberStatus,
        error: str = "",
    ) -> TeamMember:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE team_members
                SET status = ?, error = ?, updated_at = ?
                WHERE thread_id = ? AND name = ?
                """,
                (status, error, now, thread_id, name),
            )
            member = self._get_member_conn(conn, thread_id, name)
        if member is None:
            raise KeyError(f"Teammate not found: {name}")
        return member

    def get_member(self, thread_id: str, name: str) -> TeamMember:
        with self._connect() as conn:
            member = self._get_member_conn(conn, thread_id, name)
        if member is None:
            raise KeyError(f"Teammate not found: {name}")
        return member

    def list_members(self, *, thread_id: str) -> list[TeamMember]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM team_members
                WHERE thread_id = ?
                ORDER BY created_at ASC, name ASC
                """,
                (thread_id,),
            ).fetchall()
        return [self._row_to_member(row) for row in rows]

    def send_message(
        self,
        *,
        thread_id: str,
        from_agent: str,
        to_agent: str,
        content: str,
        msg_type: str = "message",
        metadata: Mapping[str, Any] | None = None,
    ) -> TeamMessage:
        clean_thread_id = _clean_required(thread_id, "thread_id")
        clean_from = _clean_required(from_agent, "from_agent")
        clean_to = _clean_required(to_agent, "to_agent")
        clean_content = _clean_required(content, "content")
        clean_type = str(msg_type or "message").strip() or "message"
        clean_metadata = dict(metadata or {})
        now = _utc_now()
        message = TeamMessage(
            id=_new_message_id(),
            thread_id=clean_thread_id,
            from_agent=clean_from,
            to_agent=clean_to,
            content=clean_content,
            msg_type=clean_type,
            created_at=now,
            consumed_at=None,
            metadata=clean_metadata,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO team_messages (
                  id, thread_id, from_agent, to_agent, content, msg_type,
                  created_at, consumed_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.id,
                    message.thread_id,
                    message.from_agent,
                    message.to_agent,
                    message.content,
                    message.msg_type,
                    message.created_at,
                    message.consumed_at,
                    json.dumps(message.metadata, ensure_ascii=False, default=str),
                ),
            )
        return message

    def create_protocol_request(
        self,
        *,
        thread_id: str,
        protocol_type: TeamProtocolType,
        sender: str,
        target: str,
        payload: str = "",
    ) -> TeamProtocolRequest:
        clean_thread_id = _clean_required(thread_id, "thread_id")
        clean_sender = _clean_required(sender, "sender")
        clean_target = _clean_required(target, "target")
        clean_type = str(protocol_type).strip()
        if clean_type not in {"shutdown", "plan_approval", "permission_approval"}:
            msg = f"Unsupported team protocol type: {clean_type}"
            raise ValueError(msg)
        now = _utc_now()
        request = TeamProtocolRequest(
            thread_id=clean_thread_id,
            request_id=_new_request_id(),
            protocol_type=clean_type,  # type: ignore[arg-type]
            sender=clean_sender,
            target=clean_target,
            status="pending",
            payload=str(payload or "").strip(),
            response_content="",
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO team_protocol_requests (
                  thread_id, request_id, protocol_type, sender, target, status,
                  payload, response_content, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request.thread_id,
                    request.request_id,
                    request.protocol_type,
                    request.sender,
                    request.target,
                    request.status,
                    request.payload,
                    request.response_content,
                    request.created_at,
                    request.updated_at,
                ),
            )
        return request

    def get_protocol_request(
        self,
        *,
        thread_id: str,
        request_id: str,
    ) -> TeamProtocolRequest:
        with self._connect() as conn:
            request = self._get_protocol_request_conn(conn, thread_id, request_id)
        if request is None:
            raise KeyError(f"Protocol request not found: {request_id}")
        return request

    def list_protocol_requests(
        self,
        *,
        thread_id: str,
        limit: int = 50,
    ) -> list[TeamProtocolRequest]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM team_protocol_requests
                WHERE thread_id = ?
                ORDER BY created_at ASC, request_id ASC
                LIMIT ?
                """,
                (thread_id, max(1, int(limit))),
            ).fetchall()
        return [self._row_to_protocol_request(row) for row in rows]

    def match_protocol_response(
        self,
        *,
        thread_id: str,
        response_type: str,
        request_id: str,
        approve: bool,
        response_content: str = "",
    ) -> TeamProtocolResult:
        clean_type = str(response_type or "").strip()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            request = self._get_protocol_request_conn(conn, thread_id, request_id)
            if request is None:
                return TeamProtocolResult(
                    ok=False,
                    status="unknown_request",
                    message=f"Protocol request not found: {request_id}",
                )
            if not _response_matches_protocol(request.protocol_type, clean_type):
                return TeamProtocolResult(
                    ok=False,
                    status="type_mismatch",
                    request=request,
                    message=(
                        f"Response {clean_type} does not match "
                        f"{request.protocol_type}"
                    ),
                )
            if request.status != "pending":
                return TeamProtocolResult(
                    ok=False,
                    status="already_resolved",
                    request=request,
                    message=f"Protocol request already {request.status}",
                )

            now = _utc_now()
            next_status: TeamProtocolStatus = "approved" if approve else "rejected"
            conn.execute(
                """
                UPDATE team_protocol_requests
                SET status = ?, response_content = ?, updated_at = ?
                WHERE thread_id = ? AND request_id = ?
                """,
                (
                    next_status,
                    str(response_content or "").strip(),
                    now,
                    thread_id,
                    request_id,
                ),
            )
            updated = self._get_protocol_request_conn(conn, thread_id, request_id)
        return TeamProtocolResult(
            ok=True,
            status=next_status,
            request=updated,
            message=f"Protocol request {request_id} {next_status}",
        )

    def consume_inbox(
        self,
        *,
        thread_id: str,
        agent_name: str,
        msg_types: set[str] | frozenset[str] | None = None,
    ) -> list[TeamMessage]:
        now = _utc_now()
        clean_types = tuple(sorted(str(msg_type).strip() for msg_type in msg_types or []))
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if clean_types:
                placeholders = ", ".join("?" for _ in clean_types)
                rows = conn.execute(
                    f"""
                    SELECT * FROM team_messages
                    WHERE thread_id = ? AND to_agent = ? AND consumed_at IS NULL
                      AND msg_type IN ({placeholders})
                    ORDER BY created_at ASC, id ASC
                    """,
                    (thread_id, agent_name, *clean_types),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM team_messages
                    WHERE thread_id = ? AND to_agent = ? AND consumed_at IS NULL
                    ORDER BY created_at ASC, id ASC
                    """,
                    (thread_id, agent_name),
                ).fetchall()
            message_ids = [row["id"] for row in rows]
            if message_ids:
                placeholders = ", ".join("?" for _ in message_ids)
                conn.execute(
                    f"UPDATE team_messages SET consumed_at = ? WHERE id IN ({placeholders})",
                    (now, *message_ids),
                )
        return [self._row_to_message(row) for row in rows]

    def list_messages(self, *, thread_id: str, limit: int = 50) -> list[TeamMessage]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM team_messages
                WHERE thread_id = ?
                ORDER BY created_at ASC, id ASC
                LIMIT ?
                """,
                (thread_id, max(1, int(limit))),
            ).fetchall()
        return [self._row_to_message(row) for row in rows]

    def snapshot(self, *, thread_id: str) -> dict[str, list[dict]]:
        return {
            "members": [member.to_dict() for member in self.list_members(thread_id=thread_id)],
            "messages": [
                message.to_dict()
                for message in self.list_messages(thread_id=thread_id)
            ],
            "protocols": [
                request.to_dict()
                for request in self.list_protocol_requests(thread_id=thread_id)
            ],
        }

    def _get_member_conn(
        self,
        conn: sqlite3.Connection,
        thread_id: str,
        name: str,
    ) -> TeamMember | None:
        row = conn.execute(
            "SELECT * FROM team_members WHERE thread_id = ? AND name = ?",
            (thread_id, name),
        ).fetchone()
        return None if row is None else self._row_to_member(row)

    def _row_to_member(self, row: sqlite3.Row) -> TeamMember:
        return TeamMember(
            thread_id=row["thread_id"],
            name=row["name"],
            role=row["role"],
            prompt=row["prompt"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            error=row["error"],
        )

    def _row_to_message(self, row: sqlite3.Row) -> TeamMessage:
        raw_metadata = "{}"
        if "metadata_json" in row.keys():
            raw_metadata = row["metadata_json"] or "{}"
        try:
            parsed_metadata = json.loads(raw_metadata)
        except json.JSONDecodeError:
            parsed_metadata = {}
        metadata = parsed_metadata if isinstance(parsed_metadata, dict) else {}
        return TeamMessage(
            id=row["id"],
            thread_id=row["thread_id"],
            from_agent=row["from_agent"],
            to_agent=row["to_agent"],
            content=row["content"],
            msg_type=row["msg_type"],
            created_at=row["created_at"],
            consumed_at=row["consumed_at"],
            metadata=metadata,
        )

    def _get_protocol_request_conn(
        self,
        conn: sqlite3.Connection,
        thread_id: str,
        request_id: str,
    ) -> TeamProtocolRequest | None:
        row = conn.execute(
            """
            SELECT * FROM team_protocol_requests
            WHERE thread_id = ? AND request_id = ?
            """,
            (thread_id, request_id),
        ).fetchone()
        return None if row is None else self._row_to_protocol_request(row)

    def _row_to_protocol_request(self, row: sqlite3.Row) -> TeamProtocolRequest:
        return TeamProtocolRequest(
            thread_id=row["thread_id"],
            request_id=row["request_id"],
            protocol_type=row["protocol_type"],
            sender=row["sender"],
            target=row["target"],
            status=row["status"],
            payload=row["payload"],
            response_content=row["response_content"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


class AgentTeamManager:
    def __init__(
        self,
        store: AgentTeamStore,
        *,
        task_store: AgentTaskStore | None = None,
        worktree_manager: Any | None = None,
        teammate_runner: Any | None = None,
        enable_idle_loops: bool = False,
        idle_poll_interval_seconds: float = 1.0,
    ) -> None:
        self.store = store
        self.task_store = task_store
        self.worktree_manager = worktree_manager
        self.teammate_runner = teammate_runner
        self._idle_loop = (
            TeamIdleLoopService(
                self,
                poll_interval_seconds=idle_poll_interval_seconds,
            )
            if enable_idle_loops
            else None
        )

    def spawn_teammate(
        self,
        *,
        thread_id: str,
        name: str,
        role: str,
        prompt: str,
    ) -> TeamMemberResult:
        result = self.store.try_register_member(
            thread_id=thread_id,
            name=name,
            role=role,
            prompt=prompt,
        )
        if result.ok:
            self.store.send_message(
                thread_id=thread_id,
                from_agent="lead",
                to_agent=name,
                content=prompt,
                msg_type="task_assignment",
            )
            if self._idle_loop is not None:
                self._idle_loop.start(thread_id=thread_id, teammate=name)
        return result

    def is_idle_loop_running(self, *, thread_id: str, teammate: str) -> bool:
        if self._idle_loop is None:
            return False
        return self._idle_loop.is_running(thread_id=thread_id, teammate=teammate)

    def stop_idle_loops(self) -> None:
        if self._idle_loop is not None:
            self._idle_loop.stop_all()

    def set_teammate_runner(self, teammate_runner: Any | None) -> None:
        self.teammate_runner = teammate_runner

    def send_message(
        self,
        *,
        thread_id: str,
        from_agent: str,
        to_agent: str,
        content: str,
        msg_type: str = "message",
        metadata: Mapping[str, Any] | None = None,
    ) -> TeamMessage:
        return self.store.send_message(
            thread_id=thread_id,
            from_agent=from_agent,
            to_agent=to_agent,
            content=content,
            msg_type=msg_type,
            metadata=metadata,
        )

    def request_shutdown(
        self,
        *,
        thread_id: str,
        teammate: str,
        reason: str = "",
    ) -> TeamProtocolRequest:
        content = reason.strip() or "Please shut down gracefully."
        request = self.store.create_protocol_request(
            thread_id=thread_id,
            protocol_type="shutdown",
            sender="lead",
            target=teammate,
            payload=content,
        )
        self.send_message(
            thread_id=thread_id,
            from_agent="lead",
            to_agent=teammate,
            content=content,
            msg_type="shutdown_request",
            metadata={
                "request_id": request.request_id,
                "protocol": "shutdown",
            },
        )
        return request

    def request_plan(
        self,
        *,
        thread_id: str,
        teammate: str,
        task: str,
    ) -> TeamMessage:
        content = f"Please submit a plan for: {task.strip()}"
        return self.send_message(
            thread_id=thread_id,
            from_agent="lead",
            to_agent=teammate,
            content=content,
            msg_type="plan_request",
            metadata={"protocol": "plan_approval"},
        )

    def submit_plan(
        self,
        *,
        thread_id: str,
        from_agent: str,
        plan: str,
    ) -> TeamProtocolRequest:
        request = self.store.create_protocol_request(
            thread_id=thread_id,
            protocol_type="plan_approval",
            sender=from_agent,
            target="lead",
            payload=plan,
        )
        self.send_message(
            thread_id=thread_id,
            from_agent=from_agent,
            to_agent="lead",
            content=plan,
            msg_type="plan_approval_request",
            metadata={
                "request_id": request.request_id,
                "protocol": "plan_approval",
            },
        )
        return request

    def review_plan(
        self,
        *,
        thread_id: str,
        request_id: str,
        approve: bool,
        feedback: str = "",
    ) -> TeamProtocolResult:
        try:
            request = self.store.get_protocol_request(
                thread_id=thread_id,
                request_id=request_id,
            )
        except KeyError:
            return TeamProtocolResult(
                ok=False,
                status="unknown_request",
                message=f"Protocol request not found: {request_id}",
            )
        if request.protocol_type != "plan_approval":
            return TeamProtocolResult(
                ok=False,
                status="type_mismatch",
                request=request,
                message=f"Protocol request {request_id} is not a plan approval",
            )
        result = self.match_protocol_response(
            thread_id=thread_id,
            response_type="plan_approval_response",
            request_id=request_id,
            approve=approve,
            response_content=feedback or ("Approved" if approve else "Rejected"),
        )
        if result.ok and result.request is not None:
            self.send_message(
                thread_id=thread_id,
                from_agent="lead",
                to_agent=result.request.sender,
                content=feedback or ("Approved" if approve else "Rejected"),
                msg_type="plan_approval_response",
                metadata={
                    "request_id": request_id,
                    "approve": approve,
                    "protocol": "plan_approval",
                },
            )
        return result

    def submit_permission_request(
        self,
        *,
        thread_id: str,
        from_agent: str,
        tool_name: str,
        args: Mapping[str, Any],
        reason: str = "",
    ) -> TeamProtocolRequest:
        payload = json.dumps(
            {
                "tool_name": tool_name,
                "args": dict(args),
                "reason": reason,
            },
            ensure_ascii=False,
            default=str,
            sort_keys=True,
        )
        request = self.store.create_protocol_request(
            thread_id=thread_id,
            protocol_type="permission_approval",
            sender=from_agent,
            target="lead",
            payload=payload,
        )
        self.send_message(
            thread_id=thread_id,
            from_agent=from_agent,
            to_agent="lead",
            content=f"Permission requested for {tool_name}: {payload}",
            msg_type="permission_approval_request",
            metadata={
                "request_id": request.request_id,
                "protocol": "permission_approval",
                "tool_name": tool_name,
                "risk_level": "high",
            },
        )
        return request

    def review_permission(
        self,
        *,
        thread_id: str,
        request_id: str,
        approve: bool,
        feedback: str = "",
    ) -> TeamProtocolResult:
        try:
            request = self.store.get_protocol_request(
                thread_id=thread_id,
                request_id=request_id,
            )
        except KeyError:
            return TeamProtocolResult(
                ok=False,
                status="unknown_request",
                message=f"Protocol request not found: {request_id}",
            )
        if request.protocol_type != "permission_approval":
            return TeamProtocolResult(
                ok=False,
                status="type_mismatch",
                request=request,
                message=f"Protocol request {request_id} is not a permission approval",
            )
        result = self.match_protocol_response(
            thread_id=thread_id,
            response_type="permission_approval_response",
            request_id=request_id,
            approve=approve,
            response_content=feedback or ("Approved" if approve else "Rejected"),
        )
        if result.ok and result.request is not None:
            self.send_message(
                thread_id=thread_id,
                from_agent="lead",
                to_agent=result.request.sender,
                content=feedback or ("Approved" if approve else "Rejected"),
                msg_type="permission_approval_response",
                metadata={
                    "request_id": request_id,
                    "approve": approve,
                    "protocol": "permission_approval",
                },
            )
        return result

    def match_protocol_response(
        self,
        *,
        thread_id: str,
        response_type: str,
        request_id: str,
        approve: bool,
        response_content: str = "",
    ) -> TeamProtocolResult:
        return self.store.match_protocol_response(
            thread_id=thread_id,
            response_type=response_type,
            request_id=request_id,
            approve=approve,
            response_content=response_content,
        )

    def collect_notifications(
        self,
        *,
        thread_id: str,
        agent_name: str = "lead",
    ) -> list[str]:
        messages = self.store.consume_inbox(thread_id=thread_id, agent_name=agent_name)
        for message in messages:
            self._route_protocol_message(thread_id=thread_id, message=message)
        return [format_team_notification(message) for message in messages]

    def snapshot(self, *, thread_id: str) -> dict[str, list[dict]]:
        return self.store.snapshot(thread_id=thread_id)

    def _route_protocol_message(
        self,
        *,
        thread_id: str,
        message: TeamMessage,
    ) -> None:
        request_id = str(message.metadata.get("request_id") or "").strip()
        if not request_id or not message.msg_type.endswith("_response"):
            return
        approve = _approval_from_message(message)
        self.match_protocol_response(
            thread_id=thread_id,
            response_type=message.msg_type,
            request_id=request_id,
            approve=approve,
            response_content=message.content,
        )


class TeamIdleLoopService:
    def __init__(
        self,
        manager: AgentTeamManager,
        *,
        poll_interval_seconds: float = 1.0,
    ) -> None:
        self.manager = manager
        self.poll_interval_seconds = max(0.01, float(poll_interval_seconds))
        self._threads: dict[tuple[str, str], threading.Thread] = {}
        self._stop_events: dict[tuple[str, str], threading.Event] = {}
        self._lock = threading.Lock()

    def process_once(self, *, thread_id: str, teammate: str) -> TeamIdleStepResult:
        messages = self.manager.store.consume_inbox(
            thread_id=thread_id,
            agent_name=teammate,
            msg_types=_TEAM_IDLE_PROTOCOL_MESSAGE_TYPES,
        )
        should_stop = False
        for message in messages:
            if message.msg_type == "shutdown_request":
                request_id = str(message.metadata.get("request_id") or "").strip()
                self.manager.send_message(
                    thread_id=thread_id,
                    from_agent=teammate,
                    to_agent="lead",
                    content="Shutting down gracefully.",
                    msg_type="shutdown_response",
                    metadata={
                        "request_id": request_id,
                        "approve": True,
                        "protocol": "shutdown",
                    },
                )
                self.manager.store.mark_member(
                    thread_id=thread_id,
                    name=teammate,
                    status="completed",
                )
                should_stop = True
                continue
            self.manager.store.mark_member(
                thread_id=thread_id,
                name=teammate,
                status="idle",
            )
        if should_stop:
            return TeamIdleStepResult(processed=len(messages), should_stop=should_stop)
        should_stop = self._claim_next_task(thread_id=thread_id, teammate=teammate)
        return TeamIdleStepResult(processed=len(messages), should_stop=should_stop)

    def _claim_next_task(self, *, thread_id: str, teammate: str) -> bool:
        task_store = self.manager.task_store
        if task_store is None:
            return False
        for task in task_store.list_claimable_tasks():
            runner = self.manager.teammate_runner
            if runner is not None and not runner.can_run_task(task):
                continue
            result = task_store.claim_task(task.id, owner=teammate)
            if not result.ok or result.task is None:
                continue
            cwd = None
            if self.manager.worktree_manager is not None:
                cwd = self.manager.worktree_manager.resolve_task_cwd(result.task)
            self.manager.store.mark_member(
                thread_id=thread_id,
                name=teammate,
                status="active",
            )
            metadata = {
                "task_id": result.task.id,
                "owner": teammate,
                "protocol": "autonomous_task_claim",
            }
            if result.task.worktree:
                metadata["worktree"] = result.task.worktree
            if cwd is not None:
                metadata["cwd"] = str(cwd)
            content = f"Auto-claimed task {result.task.id}: {result.task.subject}"
            if result.task.worktree:
                content = f"{content} (worktree={result.task.worktree})"
            self.manager.send_message(
                thread_id=thread_id,
                from_agent=teammate,
                to_agent="lead",
                content=content,
                msg_type="task_claimed",
                metadata=metadata,
            )
            if runner is not None:
                run_result = runner.run_claimed_task(
                    thread_id=thread_id,
                    teammate=teammate,
                    task=result.task,
                )
                return run_result.status == "failed"
            return False
        return False

    def start(self, *, thread_id: str, teammate: str) -> None:
        key = (thread_id, teammate)
        with self._lock:
            existing = self._threads.get(key)
            if existing is not None and existing.is_alive():
                return
            stop_event = threading.Event()
            thread = threading.Thread(
                target=self._run,
                args=(thread_id, teammate, stop_event),
                name=f"opendesign-team-idle-{thread_id}-{teammate}",
                daemon=True,
            )
            self._stop_events[key] = stop_event
            self._threads[key] = thread
            self.manager.store.mark_member(
                thread_id=thread_id,
                name=teammate,
                status="idle",
            )
            thread.start()

    def is_running(self, *, thread_id: str, teammate: str) -> bool:
        key = (thread_id, teammate)
        thread = self._threads.get(key)
        return bool(thread is not None and thread.is_alive())

    def stop(self, *, thread_id: str, teammate: str) -> None:
        key = (thread_id, teammate)
        stop_event = self._stop_events.get(key)
        if stop_event is not None:
            stop_event.set()

    def stop_all(self) -> None:
        for stop_event in list(self._stop_events.values()):
            stop_event.set()
        for thread in list(self._threads.values()):
            if thread.is_alive():
                thread.join(timeout=1)

    def _run(
        self,
        thread_id: str,
        teammate: str,
        stop_event: threading.Event,
    ) -> None:
        try:
            while not stop_event.is_set():
                step = self.process_once(thread_id=thread_id, teammate=teammate)
                if step.should_stop:
                    stop_event.set()
                    break
                stop_event.wait(self.poll_interval_seconds)
        finally:
            key = (thread_id, teammate)
            with self._lock:
                self._stop_events.pop(key, None)
                self._threads.pop(key, None)


class TeamPermissionGate:
    def __init__(self, manager: AgentTeamManager) -> None:
        self.manager = manager

    def run_or_request(
        self,
        *,
        thread_id: str,
        teammate: str,
        tool_name: str,
        args: Mapping[str, Any],
        risk_level: str,
        execute: Callable[[], Any],
        reason: str = "",
    ) -> TeamPermissionGateResult:
        if str(risk_level or "").lower() == "read":
            return TeamPermissionGateResult(
                ok=True,
                status="executed",
                output=execute(),
            )
        request = self.manager.submit_permission_request(
            thread_id=thread_id,
            from_agent=teammate,
            tool_name=tool_name,
            args=args,
            reason=reason,
        )
        return TeamPermissionGateResult(
            ok=False,
            status="approval_required",
            request=request,
            message=f"Permission required for {tool_name} ({request.request_id})",
        )


def format_team_notification(message: TeamMessage) -> str:
    request_id = str(message.metadata.get("request_id") or "").strip()
    request_line = f"  <request_id>{escape(request_id)}</request_id>\n" if request_id else ""
    return (
        "<team_message>\n"
        f"  <id>{escape(message.id)}</id>\n"
        f"  <from>{escape(message.from_agent)}</from>\n"
        f"  <to>{escape(message.to_agent)}</to>\n"
        f"  <type>{escape(message.msg_type)}</type>\n"
        f"{request_line}"
        f"  <content>{escape(message.content)}</content>\n"
        "</team_message>"
    )


def _response_matches_protocol(protocol_type: str, response_type: str) -> bool:
    if protocol_type == "shutdown":
        return response_type in {
            "shutdown_response",
            "shutdown_approved",
            "shutdown_rejected",
        }
    if protocol_type == "plan_approval":
        return response_type == "plan_approval_response"
    if protocol_type == "permission_approval":
        return response_type == "permission_approval_response"
    return False


def _approval_from_message(message: TeamMessage) -> bool:
    approve = message.metadata.get("approve")
    if isinstance(approve, bool):
        return approve
    if message.msg_type.endswith("_approved"):
        return True
    if message.msg_type.endswith("_rejected"):
        return False
    return False
