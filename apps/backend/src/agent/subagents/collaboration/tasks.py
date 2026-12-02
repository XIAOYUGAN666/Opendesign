"""Durable application association for LangGraph child threads and runs."""

from __future__ import annotations

import json
import re
import sqlite3
from asyncio import Lock, gather, timeout, to_thread
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal, TypeVar
from uuid import UUID, uuid4, uuid5
from weakref import WeakValueDictionary

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph.message import add_messages
from langgraph.store.base import BaseStore
from pydantic import BaseModel, ConfigDict, Field

from src.agent.permission_profile.types import PermissionProfile

TaskStatus = Literal[
    "starting", "running", "waiting", "paused", "completed", "failed", "cancelled"
]
OPEN_TASK_STATUSES = ("starting", "running", "waiting", "paused")
MAX_OPEN_TASKS = 4
MAX_TEAM_THREADS = 4
SERVER_LIFETIME = uuid4()
KNOWLEDGE_TASK_TOOL_NAMES = frozenset({
    "start_knowledge_task", "check_knowledge_task", "wait_knowledge_task", "cancel_knowledge_task",
})
COLLABORATION_TOOL_NAMES = frozenset({
    "spawn_agent", "send_message", "followup_task", "wait_agent", "list_agents", "interrupt_agent",
})
_locks: WeakValueDictionary[UUID, Lock] = WeakValueDictionary()
_PATH_SEGMENT = re.compile(r"[a-z0-9_]+")
_agent_state_path: Path | None = None


@dataclass(frozen=True, slots=True)
class AgentPath:
    value: str

    def __post_init__(self) -> None:
        parts = self.value.split("/")
        if parts[:2] != ["", "root"] or any(
            segment == "root" or not _PATH_SEGMENT.fullmatch(segment)
            for segment in parts[2:]
        ):
            raise ValueError("Invalid agent path")

    @classmethod
    def parse(cls, value: str) -> AgentPath:
        return cls(value)

    @property
    def is_root(self) -> bool:
        return self.value == "/root"

    def resolve(self, target: str) -> AgentPath:
        return self.parse(target if target.startswith("/") else f"{self.value}/{target}")

    def is_prefix_of(self, other: AgentPath) -> bool:
        return other == self or other.value.startswith(f"{self.value}/")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class AgentId:
    team_id: UUID
    thread_id: UUID
    path: AgentPath


@dataclass(frozen=True, slots=True)
class TurnKey:
    thread_id: UUID
    logical_turn_id: UUID


@dataclass(frozen=True, slots=True)
class SampleKey:
    turn: TurnKey
    generation: int


class MessageKind(StrEnum):
    DISPATCH = "dispatch"
    MESSAGE = "message"
    FOLLOWUP = "followup"
    RESULT = "result"
    STEER = "steer"
    USER_INPUT_REPLY = "user_input_reply"


class SteerError(RuntimeError):
    def __init__(self, category: str):
        super().__init__(category)
        self.category = category


class WaitOutcome(StrEnum):
    MAILBOX = "mailbox"
    STEERED = "steered"
    TIMED_OUT = "timed_out"


@dataclass(frozen=True, slots=True)
class MailboxMessage:
    id: UUID
    sender: AgentId
    recipient: AgentId
    kind: MessageKind
    body: str
    parent_turn_id: UUID | None = None
    root_turn_id: UUID | None = None
    reasoning_effort: str | None = None
    user_reference_length: int | None = None

    @property
    def triggers_turn(self) -> bool:
        return self.kind in (MessageKind.DISPATCH, MessageKind.FOLLOWUP)


@dataclass(frozen=True, slots=True)
class MailboxEntry:
    sequence: int
    message: MailboxMessage


@dataclass(frozen=True, slots=True)
class MailboxBatch:
    entries: tuple[MailboxEntry, ...]
    initiating_agent: AgentId | None = None
    parent_turn_id: UUID | None = None
    root_turn_id: UUID | None = None
    reasoning_effort: str | None = None

    @classmethod
    def from_entries(cls, entries: tuple[MailboxEntry, ...]) -> MailboxBatch:
        triggers = [entry.message for entry in entries if entry.message.triggers_turn]
        if not triggers:
            return cls(entries)
        first = triggers[0]
        shared_parent = first.parent_turn_id if all(
            message.parent_turn_id == first.parent_turn_id for message in triggers
        ) else None
        return cls(
            entries, first.sender, shared_parent,
            first.root_turn_id if first.parent_turn_id is not None else None,
            triggers[-1].reasoning_effort,
        )


_COORDINATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS teams (
    id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, binding_version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS agents (
    thread_id TEXT PRIMARY KEY, team_id TEXT NOT NULL REFERENCES teams(id),
    path TEXT NOT NULL, parent_id TEXT REFERENCES agents(thread_id),
    intent_id TEXT, committed INTEGER NOT NULL, starting INTEGER NOT NULL,
    authority TEXT, loaded INTEGER NOT NULL DEFAULT 0, last_loaded INTEGER NOT NULL DEFAULT 0,
    UNIQUE (team_id, path), UNIQUE (parent_id, intent_id)
);
CREATE TABLE IF NOT EXISTS turns (
    thread_id TEXT NOT NULL REFERENCES agents(thread_id), logical_id TEXT NOT NULL,
    active INTEGER NOT NULL, generation INTEGER NOT NULL DEFAULT 0,
    through_sequence INTEGER NOT NULL DEFAULT 0, answer_position INTEGER,
    physical_id TEXT, steerable INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (thread_id, logical_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_turn ON turns(thread_id) WHERE active = 1;
CREATE TABLE IF NOT EXISTS root_pauses (
    thread_id TEXT NOT NULL, logical_id TEXT NOT NULL,
    reached INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (thread_id, logical_id),
    FOREIGN KEY (thread_id, logical_id) REFERENCES turns(thread_id, logical_id)
);
CREATE TABLE IF NOT EXISTS launches (
    thread_id TEXT NOT NULL, logical_id TEXT NOT NULL, run_id TEXT, status TEXT NOT NULL,
    input_sequences TEXT NOT NULL, initiator TEXT, parent_turn_id TEXT, root_turn_id TEXT,
    reasoning_effort TEXT, result TEXT, history TEXT NOT NULL,
    interrupt_requested INTEGER NOT NULL DEFAULT 0, started_at TEXT, finished_at TEXT,
    PRIMARY KEY (thread_id, logical_id),
    FOREIGN KEY (thread_id, logical_id) REFERENCES turns(thread_id, logical_id)
);
CREATE TABLE IF NOT EXISTS mailbox (
    sequence INTEGER PRIMARY KEY, message_id TEXT NOT NULL,
    sender TEXT NOT NULL REFERENCES agents(thread_id),
    recipient TEXT NOT NULL REFERENCES agents(thread_id),
    kind TEXT NOT NULL, body TEXT NOT NULL, parent_turn_id TEXT, root_turn_id TEXT,
    reasoning_effort TEXT, assigned_turn TEXT, consumed INTEGER NOT NULL DEFAULT 0, accepted_at TEXT NOT NULL,
    user_reference_length INTEGER,
    UNIQUE (sender, message_id)
);
CREATE INDEX IF NOT EXISTS pending_mail ON mailbox(recipient, consumed, sequence);
CREATE TABLE IF NOT EXISTS admissions (
    thread_id TEXT NOT NULL, logical_id TEXT NOT NULL, call_id TEXT NOT NULL,
    action_key TEXT, pending INTEGER NOT NULL, receipt_identity TEXT,
    PRIMARY KEY (thread_id, logical_id, call_id),
    FOREIGN KEY (thread_id, logical_id) REFERENCES turns(thread_id, logical_id)
);
CREATE TABLE IF NOT EXISTS collaboration_approvals (
    thread_id TEXT NOT NULL, logical_id TEXT NOT NULL, generation INTEGER NOT NULL,
    checkpoint_id TEXT NOT NULL, interrupts TEXT NOT NULL, call_ids TEXT NOT NULL,
    state TEXT NOT NULL, replacement_seq INTEGER, resume_id TEXT,
    PRIMARY KEY (thread_id, logical_id, generation),
    FOREIGN KEY (thread_id, logical_id) REFERENCES turns(thread_id, logical_id)
);
CREATE INDEX IF NOT EXISTS unknown_action ON admissions(thread_id, action_key) WHERE pending = 1;
"""

T = TypeVar("T")


class TaskTool(BaseModel):
    model_config = ConfigDict(frozen=True)

    connector: str
    name: str
    schema_digest: str


class TaskEvent(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    action: Literal["started", "queued", "updated", "reviewing", "waiting", "paused", "continued", "completed", "reported", "failed", "cancelled", "consumed"]
    time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    text: str | None = None
    message_id: str | None = Field(default=None, alias="messageId")
    event_id: str | None = Field(default_factory=lambda: None, alias="eventId")
    source_agent_path: str | None = Field(default_factory=lambda: None, alias="sourceAgentPath")
    target_agent_path: str | None = Field(default_factory=lambda: None, alias="targetAgentPath")
    direction: Literal["incoming", "outgoing"] | None = Field(default_factory=lambda: None)
    logical_turn_id: UUID | None = Field(default_factory=lambda: None, alias="logicalTurnId")
    initiating_turn_id: UUID | None = Field(default_factory=lambda: None, alias="initiatingTurnId")
    sequence: int | None = Field(default_factory=lambda: None)
    run_id: UUID | None = Field(default=None, alias="runId")


class TaskRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    parent_thread_id: UUID
    parent_run_id: UUID
    workspace_id: UUID
    workspace_binding_version: int
    role_id: str
    role_name: str
    source_name: str | None = None
    task_name: str
    tool_call_id: str | None = None
    package_version: str | None = None
    installation_id: str | None = None
    model: str
    reasoning_effort: str | None = None
    fixed_reasoning_effort: str | None = None
    permission_profile: PermissionProfile
    permission_profile_revision: int
    allowed_tools: tuple[TaskTool, ...] = ()
    dispatch_id: UUID | None = None
    logical_turn_id: UUID | None = None
    server_lifetime: UUID = Field(default_factory=lambda: SERVER_LIFETIME)
    followups: tuple[str, ...] = ()
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    reported_at: datetime | None = None
    run_id: UUID | None = None
    status: TaskStatus = "starting"
    events: tuple[TaskEvent, ...] = ()

    def record(self, action, text=None, *, message_id=None, event_run_id=None, **fields):
        return self.model_copy(update={
            **fields,
            "events": self.events + (TaskEvent(action=action, text=text, message_id=message_id, run_id=event_run_id),),
        })

    def accept_run(self, run_id: UUID) -> TaskRecord:
        events = self.events
        if events and events[-1].action in {"started", "updated"} and events[-1].run_id is None:
            events = (*events[:-1], events[-1].model_copy(update={"run_id": run_id}))
        return self.model_copy(update={"status": "running", "run_id": run_id, "events": events})


@dataclass(frozen=True, slots=True)
class ChildTurn:
    turn: TurnKey
    status: str
    run_id: UUID | None
    input_sequences: tuple[int, ...]
    initiator: UUID | None
    parent_turn_id: UUID | None
    root_turn_id: UUID | None
    reasoning_effort: str | None
    result: str | None
    history: tuple[dict, ...]
    interrupt_requested: bool
    started_at: datetime | None
    finished_at: datetime | None


@dataclass(frozen=True, slots=True)
class ApprovalPause:
    sample: SampleKey
    checkpoint_id: str
    interrupt_ids: tuple[str, ...]
    tool_ids: tuple[str, ...]
    state: str
    resume_id: UUID | None = None



class TaskRepository:
    def __init__(self, store: BaseStore, *, coordination_path: Path | None = None):
        self.store = store
        self._coordination_path = coordination_path

    @classmethod
    def configured(cls, store: BaseStore) -> TaskRepository | None:
        return None if _agent_state_path is None else cls(store, coordination_path=_agent_state_path)

    @staticmethod
    def is_configured() -> bool:
        return _agent_state_path is not None

    async def initialize_coordination(self) -> None:
        def initialize():
            with closing(self._connect()) as db, db:
                db.executescript(_COORDINATION_SCHEMA)
                db.execute("BEGIN IMMEDIATE")
                columns = {row["name"] for row in db.execute("PRAGMA table_info(mailbox)")}
                if "user_reference_length" not in columns:
                    db.execute("ALTER TABLE mailbox ADD COLUMN user_reference_length INTEGER")

        await to_thread(initialize)

    def _connect(self) -> sqlite3.Connection:
        if self._coordination_path is None:
            raise RuntimeError("Coordination state unavailable")
        db = sqlite3.connect(self._coordination_path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    async def _transaction(self, action: Callable[[sqlite3.Connection], T]) -> T:
        def run() -> T:
            with closing(self._connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                return action(db)

        return await to_thread(run)

    async def register_team(self, root_thread_id: UUID, workspace_id: UUID, binding_version: int) -> AgentId:
        root = AgentId(root_thread_id, root_thread_id, AgentPath.parse("/root"))

        def register(db: sqlite3.Connection) -> AgentId:
            team_id = str(root.team_id)
            prior = db.execute(
                "SELECT workspace_id, binding_version FROM teams WHERE id = ?", (team_id,)
            ).fetchone()
            binding = (str(workspace_id), binding_version)
            if prior is not None:
                if tuple(prior) != binding:
                    raise PermissionError("Team binding does not match")
                return root
            db.execute("INSERT INTO teams VALUES (?, ?, ?)", (team_id, *binding))
            db.execute(
                "INSERT INTO agents (thread_id, team_id, path, committed, starting, loaded) VALUES (?, ?, ?, 1, 0, 1)",
                (str(root.thread_id), team_id, str(root.path)),
            )
            return root

        return await self._transaction(register)

    @staticmethod
    def _member(db: sqlite3.Connection, agent: AgentId, *, committed: bool = True) -> sqlite3.Row:
        row = db.execute(
            "SELECT * FROM agents WHERE thread_id = ? AND team_id = ? AND path = ?",
            (str(agent.thread_id), str(agent.team_id), str(agent.path)),
        ).fetchone()
        if row is None or (committed and not row["committed"]):
            raise PermissionError("Agent is unavailable")
        return row

    @staticmethod
    def _at_capacity(db: sqlite3.Connection, team_id: UUID) -> bool:
        occupied = db.execute(
            """
            SELECT COUNT(*) FROM agents
            WHERE team_id = ? AND parent_id IS NOT NULL
              AND (starting = 1 OR EXISTS (
                SELECT 1 FROM turns WHERE turns.thread_id = agents.thread_id AND active = 1
              ))
            """,
            (str(team_id),),
        ).fetchone()[0]
        return occupied >= MAX_TEAM_THREADS - 1

    async def reserve_spawn(
        self, parent: AgentId, name: str, intent_id: UUID, proposed_thread_id: UUID,
    ) -> AgentId | Literal["path_conflict", "capacity_unavailable"]:
        path = AgentPath.parse(f"{parent.path}/{name}")
        if "/" in name:
            raise ValueError("Expected one agent name")

        def reserve(db: sqlite3.Connection) -> AgentId | Literal["path_conflict", "capacity_unavailable"]:
            self._member(db, parent)
            prior = db.execute(
                "SELECT thread_id, path FROM agents WHERE parent_id = ? AND intent_id = ?",
                (str(parent.thread_id), str(intent_id)),
            ).fetchone()
            if prior is not None:
                if prior["path"] != str(path):
                    raise ValueError("Spawn intent does not match")
                return AgentId(parent.team_id, UUID(prior["thread_id"]), path)
            existing = db.execute(
                "SELECT 1 FROM agents WHERE (team_id = ? AND path = ?) OR thread_id = ?",
                (str(parent.team_id), str(path), str(proposed_thread_id)),
            ).fetchone()
            if existing is not None:
                return "path_conflict"
            if self._at_capacity(db, parent.team_id):
                return "capacity_unavailable"
            db.execute(
                "INSERT INTO agents (thread_id, team_id, path, parent_id, intent_id, committed, starting) VALUES (?, ?, ?, ?, ?, 0, 1)",
                (str(proposed_thread_id), str(parent.team_id), str(path), str(parent.thread_id), str(intent_id)),
            )
            return AgentId(parent.team_id, proposed_thread_id, path)

        return await self._transaction(reserve)

    async def commit_spawn(self, agent: AgentId) -> None:
        def commit(db: sqlite3.Connection) -> None:
            self._member(db, agent, committed=False)
            db.execute("UPDATE agents SET committed = 1 WHERE thread_id = ?", (str(agent.thread_id),))

        await self._transaction(commit)

    async def release_spawn(self, agent: AgentId) -> bool:
        def release(db: sqlite3.Connection) -> bool:
            result = db.execute(
                "DELETE FROM agents WHERE thread_id = ? AND team_id = ? AND path = ? AND committed = 0",
                (str(agent.thread_id), str(agent.team_id), str(agent.path)),
            )
            return result.rowcount == 1

        return await self._transaction(release)

    async def reserve_turn(self, agent: AgentId, proposed_turn_id: UUID) -> TurnKey | None:
        def reserve(db: sqlite3.Connection) -> TurnKey | None:
            member = self._member(db, agent)
            thread_id = str(agent.thread_id)
            active = db.execute(
                "SELECT logical_id FROM turns WHERE thread_id = ? AND active = 1", (thread_id,)
            ).fetchone()
            if active is not None:
                return TurnKey(agent.thread_id, UUID(active["logical_id"]))
            if (
                not agent.path.is_root and not member["starting"]
                and self._at_capacity(db, agent.team_id)
            ):
                return None
            result = db.execute(
                "INSERT OR IGNORE INTO turns (thread_id, logical_id, active) VALUES (?, ?, 1)",
                (thread_id, str(proposed_turn_id)),
            )
            if result.rowcount != 1:
                return None
            db.execute("UPDATE agents SET starting = 0 WHERE thread_id = ?", (thread_id,))
            return TurnKey(agent.thread_id, proposed_turn_id)

        return await self._transaction(reserve)

    @staticmethod
    def _mail_entry(row: sqlite3.Row, sender: AgentId, recipient: AgentId) -> MailboxEntry:
        return MailboxEntry(
            row["sequence"],
            MailboxMessage(
                UUID(row["message_id"]), sender, recipient, MessageKind(row["kind"]), row["body"],
                UUID(row["parent_turn_id"]) if row["parent_turn_id"] else None,
                UUID(row["root_turn_id"]) if row["root_turn_id"] else None,
                row["reasoning_effort"],
                row["user_reference_length"],
            ),
        )

    def _enqueue(self, db: sqlite3.Connection, message: MailboxMessage) -> MailboxEntry:
        sender = self._member(db, message.sender)
        self._member(db, message.recipient)
        if message.sender.team_id != message.recipient.team_id:
            raise PermissionError("Agent is unavailable")
        if message.kind is MessageKind.RESULT and sender["parent_id"] != str(message.recipient.thread_id):
            raise PermissionError("Agent is unavailable")
        if message.triggers_turn and message.recipient.path.is_root:
            raise PermissionError("Agent is unavailable")
        if not message.body.strip():
            raise ValueError("Empty agent message")
        address = (str(message.sender.thread_id), str(message.id))
        prior = db.execute(
            "SELECT * FROM mailbox WHERE sender = ? AND message_id = ?", address
        ).fetchone()
        if prior is not None:
            entry = self._mail_entry(prior, message.sender, message.recipient)
            if prior["recipient"] != str(message.recipient.thread_id) or entry.message != message:
                raise ValueError("Message identity does not match")
            return entry
        result = db.execute(
            """
            INSERT INTO mailbox (
                sender, message_id, recipient, kind, body, parent_turn_id, root_turn_id,
                reasoning_effort, accepted_at, user_reference_length
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                *address, str(message.recipient.thread_id), message.kind.value, message.body,
                str(message.parent_turn_id) if message.parent_turn_id else None,
                str(message.root_turn_id) if message.root_turn_id else None, message.reasoning_effort, datetime.now(UTC).isoformat(),
                message.user_reference_length,
            ),
        )
        assert result.lastrowid is not None
        if message.kind is MessageKind.FOLLOWUP:
            active = db.execute(
                "SELECT * FROM turns WHERE thread_id = ? AND active = 1", (str(message.recipient.thread_id),),
            ).fetchone()
            if active is not None:
                self._supersede_if_eligible(
                    db, TurnKey(message.recipient.thread_id, UUID(active["logical_id"])), active,
                )
        return MailboxEntry(result.lastrowid, message)

    async def enqueue(self, message: MailboxMessage) -> MailboxEntry:
        return await self._transaction(lambda db: self._enqueue(db, message))

    @staticmethod
    def _turn(db: sqlite3.Connection, turn: TurnKey) -> sqlite3.Row:
        row = db.execute(
            "SELECT * FROM turns WHERE thread_id = ? AND logical_id = ?",
            (str(turn.thread_id), str(turn.logical_turn_id)),
        ).fetchone()
        if row is None or not row["active"]:
            raise ValueError("Turn is inactive")
        return row

    def _assign(self, db: sqlite3.Connection, turn: TurnKey) -> MailboxBatch:
        self._turn(db, turn)
        thread_id = str(turn.thread_id)
        db.execute(
            """
            UPDATE mailbox SET assigned_turn = ?
            WHERE recipient = ? AND consumed = 0 AND assigned_turn IS NULL
              AND (kind != 'user_input_reply' OR parent_turn_id = ?)
            """,
            (str(turn.logical_turn_id), thread_id, str(turn.logical_turn_id)),
        )
        rows = db.execute(
            """
            SELECT mailbox.*, source.path AS source_path, target.path AS target_path, target.team_id
            FROM mailbox JOIN agents source ON source.thread_id = mailbox.sender
            JOIN agents target ON target.thread_id = mailbox.recipient
            WHERE recipient = ? AND assigned_turn = ? AND consumed = 0 ORDER BY sequence
            """,
            (thread_id, str(turn.logical_turn_id)),
        ).fetchall()
        entries = tuple(
            self._mail_entry(
                row,
                AgentId(UUID(row["team_id"]), UUID(row["sender"]), AgentPath.parse(row["source_path"])),
                AgentId(UUID(row["team_id"]), turn.thread_id, AgentPath.parse(row["target_path"])),
            )
            for row in rows
        )
        return MailboxBatch.from_entries(entries)

    async def assign_pending(self, turn: TurnKey) -> MailboxBatch:
        return await self._transaction(lambda db: self._assign(db, turn))

    async def ack_checkpoint(self, turn: TurnKey, sequences: tuple[int, ...]) -> None:
        def ack(db: sqlite3.Connection) -> None:
            db.executemany(
                """
                UPDATE mailbox SET consumed = 1
                WHERE recipient = ? AND assigned_turn = ? AND sequence = ?
                """,
                ((str(turn.thread_id), str(turn.logical_turn_id), sequence) for sequence in sequences),
            )

        await self._transaction(ack)

    async def begin_sample(self, turn: TurnKey, *, through: int | None = None) -> SampleKey:
        def begin(db: sqlite3.Connection) -> SampleKey:
            row = self._turn(db, turn)
            cursor = row["through_sequence"]
            if through is not None and through > cursor:
                accepted = db.execute(
                    "SELECT 1 FROM mailbox WHERE recipient = ? AND assigned_turn = ? AND sequence = ?",
                    (str(turn.thread_id), str(turn.logical_turn_id), through),
                ).fetchone()
                if accepted is None:
                    raise ValueError("Sampling cursor does not match the turn")
                cursor = through
            generation = row["generation"] + 1
            db.execute(
                "UPDATE turns SET generation = ?, through_sequence = ?, answer_position = NULL WHERE thread_id = ? AND logical_id = ?",
                (generation, cursor, str(turn.thread_id), str(turn.logical_turn_id)),
            )
            return SampleKey(turn, generation)

        return await self._transaction(begin)

    async def admit_tool(
        self, sample: SampleKey, call_id: str, *, action_key: str | None = None, receipt_identity: dict | None = None,
    ) -> Literal["admitted", "already_admitted", "superseded", "result_unknown"]:
        def admit(db: sqlite3.Connection):
            turn = sample.turn
            thread_id, logical_id = str(turn.thread_id), str(turn.logical_turn_id)
            identity = (thread_id, logical_id, call_id)
            if db.execute(
                "SELECT 1 FROM admissions WHERE thread_id = ? AND logical_id = ? AND call_id = ?",
                identity,
            ).fetchone() is not None:
                return "already_admitted"
            row = db.execute(
                "SELECT * FROM turns WHERE thread_id = ? AND logical_id = ?", (thread_id, logical_id)
            ).fetchone()
            if row is None or not row["active"] or sample.generation < 1 or row["generation"] != sample.generation:
                return "superseded"
            if not self._admission_is_current(db, sample, row):
                return "superseded"
            if action_key is not None and db.execute(
                "SELECT 1 FROM admissions WHERE thread_id = ? AND action_key = ? AND pending = 1 LIMIT 1",
                (thread_id, action_key),
            ).fetchone() is not None:
                return "result_unknown"
            db.execute(
                "INSERT INTO admissions VALUES (?, ?, ?, ?, ?, ?)",
                (*identity, action_key, int(action_key is not None), json.dumps(receipt_identity) if receipt_identity else None),
            )
            return "admitted"

        return await self._transaction(admit)

    async def complete_tool(self, turn: TurnKey, call_id: str) -> None:
        def complete(db: sqlite3.Connection) -> None:
            db.execute(
                "UPDATE admissions SET pending = 0 WHERE thread_id = ? AND logical_id = ? AND call_id = ?",
                (str(turn.thread_id), str(turn.logical_turn_id), call_id),
            )

        await self._transaction(complete)

    @staticmethod
    def _finalize(db: sqlite3.Connection, turn: TurnKey) -> None:
        keys = (str(turn.thread_id), str(turn.logical_turn_id))
        db.execute("DELETE FROM root_pauses WHERE thread_id = ? AND logical_id = ?", keys)
        db.execute("UPDATE turns SET active = 0 WHERE thread_id = ? AND logical_id = ?", keys)
        db.execute(
            "UPDATE mailbox SET assigned_turn = NULL WHERE recipient = ? AND assigned_turn = ? AND consumed = 0",
            keys,
        )

    async def finalize_turn(self, turn: TurnKey, *, physical_id: UUID | None = None) -> None:
        def finalize(db):
            if physical_id is not None:
                row = db.execute(
                    "SELECT physical_id FROM turns WHERE thread_id = ? AND logical_id = ? AND active = 1",
                    (str(turn.thread_id), str(turn.logical_turn_id)),
                ).fetchone()
                if row is None or row["physical_id"] != str(physical_id):
                    return
            self._finalize(db, turn)

        await self._transaction(finalize)


    @staticmethod
    def _agent(row: sqlite3.Row) -> AgentId:
        return AgentId(UUID(row["team_id"]), UUID(row["thread_id"]), AgentPath.parse(row["path"]))

    async def agent_for_thread(self, thread_id: UUID) -> AgentId | None:
        def lookup(db):
            row = db.execute(
                "SELECT * FROM agents WHERE thread_id = ? AND committed = 1", (str(thread_id),),
            ).fetchone()
            return self._agent(row) if row else None

        return await self._transaction(lookup)

    async def resolve_agent(self, caller: AgentId, target: str) -> AgentId | None:
        try:
            thread_id = UUID(target)
        except ValueError:
            key, value = "path", str(caller.path.resolve(target))
        else:
            key, value = "thread_id", str(thread_id)

        def lookup(db):
            self._member(db, caller)
            row = db.execute(
                f"SELECT * FROM agents WHERE team_id = ? AND {key} = ? AND committed = 1",
                (str(caller.team_id), value),
            ).fetchone()
            return self._agent(row) if row else None

        return await self._transaction(lookup)

    async def parent_agent(self, agent: AgentId) -> AgentId | None:
        def lookup(db):
            row = self._member(db, agent)
            parent = db.execute("SELECT * FROM agents WHERE thread_id = ?", (row["parent_id"],)).fetchone()
            return self._agent(parent) if parent else None

        return await self._transaction(lookup)

    async def loaded_agents(self, caller: AgentId, prefix: AgentPath) -> tuple[AgentId, ...]:
        def lookup(db):
            self._member(db, caller)
            rows = db.execute(
                "SELECT * FROM agents WHERE team_id = ? AND committed = 1 AND loaded = 1 ORDER BY path",
                (str(caller.team_id),),
            ).fetchall()
            agents = tuple(self._agent(row) for row in rows)
            return tuple(agent for agent in agents if prefix.is_prefix_of(agent.path))

        return await self._transaction(lookup)

    async def has_pending(self, turn: TurnKey) -> bool:
        def check(db):
            self._turn(db, turn)
            return db.execute(
                "SELECT 1 FROM mailbox WHERE recipient = ? AND consumed = 0 "
                "AND (assigned_turn IS NULL OR assigned_turn = ?) LIMIT 1",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).fetchone() is not None

        return await self._transaction(check)


    async def sampling_started(self, turn: TurnKey) -> bool:
        return await self._transaction(lambda db: self._turn(db, turn)["generation"] > 0)

    async def has_pending_after(self, turn: TurnKey, cursor: int | None) -> bool:
        def check(db):
            row = self._turn(db, turn)
            if row["answer_position"] is not None and not self._same_turn_input(db, turn, row, cursor):
                return False
            return db.execute(
                "SELECT 1 FROM mailbox WHERE recipient = ? AND consumed = 0 "
                "AND sequence > ? AND (assigned_turn IS NULL OR assigned_turn = ?) LIMIT 1",
                (str(turn.thread_id), max(cursor or 0, row["through_sequence"]), str(turn.logical_turn_id)),
            ).fetchone() is not None

        return await self._transaction(check)

    async def mark_answer_seen(self, turn: TurnKey) -> None:
        def mark(db):
            self._turn(db, turn)
            db.execute(
                "UPDATE turns SET answer_position = (SELECT COALESCE(MAX(sequence), 0) FROM mailbox) "
                "WHERE thread_id = ? AND logical_id = ? AND answer_position IS NULL",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            )

        await self._transaction(mark)

    @staticmethod
    def _same_turn_input(db, turn: TurnKey, row, cursor: int | None) -> bool:
        return db.execute(
            """
            SELECT 1 FROM mailbox WHERE recipient = :thread AND consumed = 0
              AND sequence > :sequence AND (assigned_turn IS NULL OR assigned_turn = :turn)
              AND (kind IN ('steer', 'user_input_reply') AND parent_turn_id = :turn
                OR kind IN ('dispatch', 'followup') AND sequence <= :answer_position)
            LIMIT 1
            """,
            {
                "thread": str(turn.thread_id), "sequence": max(cursor or 0, row["through_sequence"]),
                "turn": str(turn.logical_turn_id), "answer_position": row["answer_position"],
            },
        ).fetchone() is not None

    async def has_same_turn_input(self, turn: TurnKey, cursor: int | None) -> bool:
        return await self._transaction(
            lambda db: self._same_turn_input(db, turn, self._turn(db, turn), cursor)
        )

    async def active_turn(self, agent: AgentId) -> TurnKey | None:
        def lookup(db):
            self._member(db, agent)
            row = db.execute(
                "SELECT logical_id FROM turns WHERE thread_id = ? AND active = 1",
                (str(agent.thread_id),),
            ).fetchone()
            return TurnKey(agent.thread_id, UUID(row["logical_id"])) if row else None

        return await self._transaction(lookup)

    async def publish_child_thread(self, child: AgentId, authority: TaskRecord) -> None:
        def publish(db):
            member = self._member(db, child, committed=False)
            if member["parent_id"] != str(authority.parent_thread_id) or authority.id != child.thread_id:
                raise PermissionError("Agent is unavailable")
            binding = db.execute("SELECT * FROM teams WHERE id = ?", (str(child.team_id),)).fetchone()
            if (binding["workspace_id"], binding["binding_version"]) != (
                str(authority.workspace_id), authority.workspace_binding_version,
            ):
                raise PermissionError("Team binding does not match")
            db.execute(
                "UPDATE agents SET committed = 1, authority = COALESCE(authority, ?) WHERE thread_id = ?",
                (authority.model_dump_json(), str(child.thread_id)),
            )

        await self._transaction(publish)

    async def child_authority(self, child: AgentId) -> TaskRecord:
        def lookup(db):
            row = self._member(db, child)
            if row["authority"] is None:
                raise PermissionError("Agent is unavailable")
            return TaskRecord.model_validate_json(row["authority"])

        return await self._transaction(lookup)

    @staticmethod
    def _launch(row: sqlite3.Row) -> ChildTurn:
        return ChildTurn(
            TurnKey(UUID(row["thread_id"]), UUID(row["logical_id"])),
            row["status"], UUID(row["run_id"]) if row["run_id"] else None,
            tuple(json.loads(row["input_sequences"])),
            UUID(row["initiator"]) if row["initiator"] else None,
            UUID(row["parent_turn_id"]) if row["parent_turn_id"] else None,
            UUID(row["root_turn_id"]) if row["root_turn_id"] else None,
            row["reasoning_effort"], row["result"], tuple(json.loads(row["history"])),
            bool(row["interrupt_requested"]),
            datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            datetime.fromisoformat(row["finished_at"]) if row["finished_at"] else None,
        )

    async def active_child_turn(self, child: AgentId) -> ChildTurn | None:
        def lookup(db):
            self._member(db, child)
            row = db.execute(
                "SELECT launches.* FROM launches JOIN turns USING (thread_id, logical_id) "
                "WHERE thread_id = ? AND active = 1",
                (str(child.thread_id),),
            ).fetchone()
            return self._launch(row) if row is not None else None

        return await self._transaction(lookup)

    async def latest_child_turn(self, child: AgentId) -> ChildTurn | None:
        def lookup(db):
            self._member(db, child)
            row = db.execute(
                "SELECT * FROM launches WHERE thread_id = ? ORDER BY rowid DESC LIMIT 1",
                (str(child.thread_id),),
            ).fetchone()
            return self._launch(row) if row is not None else None

        return await self._transaction(lookup)

    async def reserve_child_turn(self, child: AgentId, turn_id: UUID, *, history=(),
    ) -> ChildTurn | None:
        def reserve(db):
            member = self._member(db, child)
            thread_id = str(child.thread_id)
            existing = db.execute(
                "SELECT launches.* FROM launches JOIN turns USING(thread_id, logical_id) "
                "WHERE thread_id = ? AND active = 1",
                (thread_id,),
            ).fetchone()
            if existing is not None:
                return self._launch(existing)
            if not member["starting"] and self._at_capacity(db, child.team_id):
                return None
            if not self._pending_trigger(db, thread_id):
                return None
            turn = TurnKey(child.thread_id, turn_id)
            db.execute(
                "INSERT INTO turns (thread_id, logical_id, active) VALUES (?, ?, 1)",
                (thread_id, str(turn_id)),
            )
            batch = self._assign(db, turn)
            values = (thread_id, str(turn_id))
            db.execute(
                "INSERT INTO launches (thread_id, logical_id, status, input_sequences, initiator, "
                "parent_turn_id, root_turn_id, reasoning_effort, history) "
                "VALUES (?, ?, 'reserved', ?, ?, ?, ?, ?, ?)",
                (
                    *values, json.dumps([entry.sequence for entry in batch.entries]),
                    str(batch.initiating_agent.thread_id) if batch.initiating_agent else None,
                    str(batch.parent_turn_id) if batch.parent_turn_id else None,
                    str(batch.root_turn_id) if batch.root_turn_id else None, batch.reasoning_effort, json.dumps(history),
                ),
            )
            self._load(db, child)
            db.execute("UPDATE agents SET starting = 0 WHERE thread_id = ?", (thread_id,))
            return self._launch(db.execute(
                "SELECT * FROM launches WHERE thread_id = ? AND logical_id = ?", values,
            ).fetchone())

        return await self._transaction(reserve)

    @staticmethod
    def _pending_trigger(db: sqlite3.Connection, thread_id: str) -> bool:
        return db.execute(
            "SELECT 1 FROM mailbox WHERE recipient = ? AND consumed = 0 AND assigned_turn IS NULL "
            "AND kind IN ('dispatch', 'followup') LIMIT 1",
            (thread_id,),
        ).fetchone() is not None

    @staticmethod
    def _load(db: sqlite3.Connection, child: AgentId) -> None:
        thread_id = str(child.thread_id)
        team = (str(child.team_id), thread_id)
        count = db.execute(
            "SELECT COUNT(*) FROM agents WHERE team_id = ? AND parent_id IS NOT NULL AND thread_id != ? AND loaded = 1",
            team,
        ).fetchone()[0]
        if count >= MAX_TEAM_THREADS - 1:
            db.execute(
                "UPDATE agents SET loaded = 0 WHERE thread_id IN ("
                "SELECT thread_id FROM agents WHERE team_id = ? AND parent_id IS NOT NULL "
                "AND thread_id != ? AND loaded = 1 AND starting = 0 AND NOT EXISTS ("
                "SELECT 1 FROM turns WHERE thread_id = agents.thread_id AND active = 1) "
                "ORDER BY last_loaded LIMIT ?)",
                (*team, count - MAX_TEAM_THREADS + 2),
            )
        db.execute(
            "UPDATE agents SET loaded = 1, last_loaded = (SELECT COALESCE(MAX(last_loaded), 0) + 1 FROM agents) "
            "WHERE thread_id = ?",
            (thread_id,),
        )

    async def claim_launch(self, turn: TurnKey) -> bool:
        def claim(db):
            self._turn(db, turn)
            return db.execute(
                "UPDATE launches SET status = 'launching' WHERE thread_id = ? AND logical_id = ? "
                "AND status = 'reserved'",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).rowcount == 1

        return await self._transaction(claim)

    async def accept_launch(self, turn: TurnKey, run_id: UUID) -> None:
        def accept(db):
            self._turn(db, turn)
            keys = (str(run_id), str(turn.thread_id), str(turn.logical_turn_id))
            updated = db.execute(
                "UPDATE launches SET status = 'running', run_id = ?, started_at = ? "
                "WHERE thread_id = ? AND logical_id = ? AND status = 'launching'",
                (keys[0], datetime.now(UTC).isoformat(), *keys[1:]),
            )
            if updated.rowcount == 0 and db.execute(
                "SELECT 1 FROM launches WHERE run_id = ? AND thread_id = ? AND logical_id = ?", keys,
            ).fetchone() is None:
                raise ValueError("Run does not match the launch")

        await self._transaction(accept)

    async def set_child_waiting(self, turn: TurnKey) -> None:
        def waiting(db):
            self._turn(db, turn)
            db.execute(
                "UPDATE launches SET status = 'waiting' WHERE thread_id = ? AND logical_id = ? AND status = 'running'",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            )

        await self._transaction(waiting)

    async def request_child_interrupt(self, turn: TurnKey) -> bool:
        def request(db):
            return db.execute(
                "UPDATE launches SET interrupt_requested = 1 WHERE thread_id = ? AND logical_id = ? "
                "AND status IN ('reserved', 'launching', 'running', 'waiting') AND interrupt_requested = 0",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).rowcount == 1

        return await self._transaction(request)

    async def conclude_child(
        self, child: AgentId, launch: ChildTurn, status: Literal["completed", "failed", "cancelled"], result: str | None,
    ) -> AgentId | None:
        def conclude(db):
            keys = (str(child.thread_id), str(launch.turn.logical_turn_id))
            updated = db.execute(
                "UPDATE launches SET status = ?, result = ?, finished_at = ? WHERE thread_id = ? AND logical_id = ? "
                "AND status IN ('reserved', 'launching', 'running', 'waiting')",
                (status, result, datetime.now(UTC).isoformat(), *keys),
            )
            if not updated.rowcount:
                return None
            row = self._member(db, child)
            parent = db.execute("SELECT * FROM agents WHERE thread_id = ?", (row["parent_id"],)).fetchone()
            if status != "cancelled" and parent is not None:
                receiver = self._agent(parent)
                self._enqueue(db, MailboxMessage(
                    uuid5(launch.turn.logical_turn_id, "terminal-result"), child, receiver,
                    MessageKind.RESULT, result or "The child turn completed.", root_turn_id=launch.root_turn_id,
                ))
            else:
                receiver = None
            self._finalize(db, launch.turn)
            return receiver

        return await self._transaction(conclude)


    async def register_approval_pause(
        self, turn: TurnKey, checkpoint_id: str, interrupt_ids: tuple[str, ...], call_ids: tuple[str, ...],
        *, expected_generation: int | None = None,
    ) -> ApprovalPause:
        def register(db):
            current = self._turn(db, turn)
            generation = current["generation"]
            if expected_generation is not None and expected_generation != generation:
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            if not generation or not interrupt_ids or not call_ids:
                raise ValueError("Approval checkpoint has no active proposal")
            keys = (str(turn.thread_id), str(turn.logical_turn_id), generation)
            prior = db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                keys,
            ).fetchone()
            if prior is not None:
                observed = self._pause(prior)
                if (observed.checkpoint_id, observed.interrupt_ids, observed.tool_ids) != (
                    checkpoint_id, interrupt_ids, call_ids,
                ):
                    raise ValueError("Approval checkpoint identity changed")
                return observed
            db.execute(
                "INSERT INTO collaboration_approvals (thread_id, logical_id, generation, checkpoint_id, "
                "interrupts, call_ids, state) VALUES (?, ?, ?, ?, ?, ?, 'pending')",
                (*keys, checkpoint_id, json.dumps(interrupt_ids), json.dumps(call_ids)),
            )
            self._supersede_if_eligible(db, turn, current)
            return self._pause(db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                keys,
            ).fetchone())

        return await self._transaction(register)

    @staticmethod
    def _pause(row) -> ApprovalPause:
        turn = TurnKey(UUID(row["thread_id"]), UUID(row["logical_id"]))
        return ApprovalPause(
            SampleKey(turn, row["generation"]), row["checkpoint_id"],
            tuple(json.loads(row["interrupts"])), tuple(json.loads(row["call_ids"])), row["state"],
            UUID(row["resume_id"]) if row["resume_id"] else None,
        )

    @staticmethod
    def _supersede_if_eligible(db, turn: TurnKey, current) -> None:
        keys = (str(turn.thread_id), str(turn.logical_turn_id), current["generation"])
        pause = db.execute(
            "SELECT state, call_ids FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
            keys,
        ).fetchone()
        if pause is None or pause["state"] not in {"pending", "user_approved"}:
            return
        selected = db.execute(
            "SELECT sequence FROM mailbox JOIN agents ON mailbox.recipient = agents.thread_id "
            "WHERE recipient = ? AND sender = agents.parent_id AND consumed = 0 AND sequence > ? "
            "AND kind = 'followup' ORDER BY sequence LIMIT 1",
            (str(turn.thread_id), current["through_sequence"]),
        ).fetchone()
        if selected is None:
            return
        admitted = {
            row["call_id"] for row in db.execute(
                "SELECT call_id FROM admissions WHERE thread_id = ? AND logical_id = ?", keys[:2],
            )
        }
        if set(json.loads(pause["call_ids"])) <= admitted:
            return
        db.execute(
            "UPDATE collaboration_approvals SET state = 'superseded', replacement_seq = ? "
            "WHERE thread_id = ? AND logical_id = ? AND generation = ?",
            (selected["sequence"], *keys),
        )

    async def claim_approval(self, pause: ApprovalPause, *, substitution: bool) -> ApprovalPause:
        def claim(db):
            turn = pause.sample.turn
            self._turn(db, turn)
            keys = (str(turn.thread_id), str(turn.logical_turn_id), pause.sample.generation)
            row = db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                keys,
            ).fetchone()
            expected = "superseded" if substitution else "pending"
            if row is None or row["state"] != expected or row["resume_id"] or row["checkpoint_id"] != pause.checkpoint_id:
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            state = "superseded" if substitution else "user_approved"
            identity = uuid4()
            db.execute(
                "UPDATE collaboration_approvals SET state = ?, resume_id = ? "
                "WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                (state, str(identity), *keys),
            )
            return ApprovalPause(pause.sample, pause.checkpoint_id, pause.interrupt_ids, pause.tool_ids, state, identity)

        return await self._transaction(claim)

    async def abort_approval_resume(self, pause: ApprovalPause) -> None:
        def abort(db):
            turn = pause.sample.turn
            db.execute(
                "UPDATE collaboration_approvals SET resume_id = NULL, state = "
                "CASE WHEN state = 'user_approved' THEN 'pending' ELSE state END "
                "WHERE thread_id = ? AND logical_id = ? AND generation = ? AND resume_id = ?",
                (str(turn.thread_id), str(turn.logical_turn_id), pause.sample.generation, str(pause.resume_id)),
            )

        await self._transaction(abort)

    async def accept_approval_resume(self, pause: ApprovalPause, run_id: UUID):
        def accept(db):
            turn = pause.sample.turn
            keys = (str(turn.thread_id), str(turn.logical_turn_id))
            self._turn(db, turn)
            row = db.execute(
                "SELECT resume_id FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                (*keys, pause.sample.generation),
            ).fetchone()
            if row is None or row["resume_id"] != str(pause.resume_id):
                raise ValueError("APPROVAL_INTERRUPT_STALE")
            db.execute(
                "UPDATE launches SET run_id = ?, status = 'running' WHERE thread_id = ? AND logical_id = ?",
                (str(run_id), *keys),
            )

        await self._transaction(accept)

    async def current_approval(self, turn: TurnKey) -> ApprovalPause | None:
        def read(db):
            current = self._turn(db, turn)
            row = db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                (str(turn.thread_id), str(turn.logical_turn_id), current["generation"]),
            ).fetchone()
            return self._pause(row) if row is not None else None

        return await self._transaction(read)

    async def approval_for_sample(self, sample: SampleKey) -> ApprovalPause | None:
        def read(db):
            row = db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
                (str(sample.turn.thread_id), str(sample.turn.logical_turn_id), sample.generation),
            ).fetchone()
            return self._pause(row) if row is not None else None

        return await self._transaction(read)

    async def unsettled_action(self, sample: SampleKey, action_key: str) -> dict | None:
        def read(db):
            row = db.execute(
                "SELECT receipt_identity FROM admissions WHERE thread_id = ? AND action_key = ? "
                "AND pending = 1 LIMIT 1",
                (str(sample.turn.thread_id), action_key),
            ).fetchone()
            if row is not None and row["receipt_identity"]:
                return json.loads(row["receipt_identity"])
            return None

        return await self._transaction(read)

    async def eligible_to_dispatch(self, sample: SampleKey) -> bool:
        def check(db):
            try:
                row = self._turn(db, sample.turn)
            except ValueError:
                return False
            return row["generation"] == sample.generation and self._admission_is_current(db, sample, row)

        return await self._transaction(check)

    def _admission_is_current(self, db, sample, row):
        pause = db.execute(
            "SELECT state FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? AND generation = ?",
            (str(sample.turn.thread_id), str(sample.turn.logical_turn_id), sample.generation),
        ).fetchone()
        if pause is not None:
            return pause["state"] != "superseded"
        return db.execute(
            "SELECT 1 FROM mailbox WHERE recipient = ? AND consumed = 0 AND sequence > ? "
            "AND (assigned_turn IS NULL OR assigned_turn = ?) LIMIT 1",
            (str(sample.turn.thread_id), row["through_sequence"], str(sample.turn.logical_turn_id)),
        ).fetchone() is None

    @staticmethod
    def configure(path: Path | None) -> None:
        global _agent_state_path
        _agent_state_path = path

    async def pollable_children(self) -> tuple[AgentId, ...]:
        def read(db):
            rows = db.execute(
                "SELECT * FROM agents WHERE parent_id IS NOT NULL AND committed = 1 AND authority IS NOT NULL AND ("
                "starting = 1 OR EXISTS (SELECT 1 FROM turns WHERE turns.thread_id = agents.thread_id AND turns.active = 1) "
                "OR EXISTS (SELECT 1 FROM mailbox WHERE recipient = agents.thread_id AND consumed = 0 "
                "AND assigned_turn IS NULL AND kind IN ('dispatch', 'followup'))"
                ") ORDER BY last_loaded DESC",
            ).fetchall()
            return tuple(self._agent(row) for row in rows)

        return await self._transaction(read)

    async def children_for_parent(self, parent: AgentId) -> tuple[AgentId, ...]:
        def read(db):
            self._member(db, parent)
            rows = db.execute(
                "SELECT * FROM agents WHERE team_id = ? AND INSTR(path, ?) = 1 "
                "AND committed = 1 AND authority IS NOT NULL "
                "AND EXISTS (SELECT 1 FROM launches WHERE launches.thread_id = agents.thread_id "
                "AND launches.run_id IS NOT NULL) ORDER BY path",
                (str(parent.team_id), f"{parent.path}/"),
            ).fetchall()
            return tuple(self._agent(row) for row in rows)

        return await self._transaction(read)

    async def enqueue_steer(self, root: AgentId, turn: TurnKey, identity: UUID, text: str) -> MailboxEntry:
        return await self._enqueue_root_input(root, turn, identity, text, MessageKind.STEER)

    async def enqueue_user_input_reply(
        self, root: AgentId, turn: TurnKey, request_id: UUID, body: str,
    ) -> MailboxEntry:
        from uuid import uuid5

        identity = uuid5(request_id, "user-input-answer")
        return await self._enqueue_root_input(root, turn, identity, body, MessageKind.USER_INPUT_REPLY)

    async def _enqueue_root_input(self, root, turn, identity, text, kind) -> MailboxEntry:
        def receive(db):
            if not root.path.is_root or turn.thread_id != root.thread_id:
                raise SteerError("steerUnavailable")
            self._member(db, root)
            message = MailboxMessage(
                identity, root, root, kind, text,
                turn.logical_turn_id, turn.logical_turn_id,
            )
            prior = db.execute(
                "SELECT 1 FROM mailbox WHERE sender = ? AND message_id = ?",
                (str(root.thread_id), str(identity)),
            ).fetchone()
            if prior is not None:
                try:
                    return self._enqueue(db, message)
                except ValueError:
                    raise SteerError("steerMessageConflict") from None
            active = db.execute(
                "SELECT logical_id, steerable FROM turns WHERE thread_id = ? AND active = 1",
                (str(root.thread_id),),
            ).fetchone()
            if active is None:
                raise SteerError("steerUnavailable")
            if active["logical_id"] != str(turn.logical_turn_id):
                raise SteerError("steerStaleTurn")
            if not active["steerable"]:
                raise SteerError("steerUnavailable")
            result = self._enqueue(db, message)
            if kind is MessageKind.STEER:
                db.execute(
                    "DELETE FROM root_pauses WHERE thread_id = ? AND logical_id = ?",
                    (str(turn.thread_id), str(turn.logical_turn_id)),
                )
            return result

        return await self._transaction(receive)

    async def has_steer(self, turn: TurnKey) -> bool:
        def pending(db):
            return db.execute(
                "SELECT 1 FROM mailbox WHERE recipient = ? AND parent_turn_id = ? "
                "AND kind IN ('steer', 'user_input_reply') AND consumed = 0 LIMIT 1",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).fetchone() is not None

        return await self._transaction(pending)

    async def track_root_run(self, root: AgentId, logical_id: UUID, physical_id: UUID, *, steerable: bool) -> TurnKey:
        def track(db):
            self._member(db, root)
            if not root.path.is_root:
                raise PermissionError("Agent is unavailable")
            thread_id = str(root.thread_id)
            active = db.execute(
                "SELECT logical_id, physical_id FROM turns WHERE thread_id = ? AND active = 1", (thread_id,),
            ).fetchone()
            if active is not None and active["logical_id"] != str(logical_id):
                raise SteerError("rootTurnAlreadyActive")
            keys = (thread_id, str(logical_id))
            if active is not None and active["physical_id"] != str(physical_id):
                db.execute("DELETE FROM root_pauses WHERE thread_id = ? AND logical_id = ?", keys)
            db.execute(
                "INSERT INTO turns (thread_id, logical_id, active, physical_id, steerable) "
                "VALUES (?, ?, 1, ?, ?) ON CONFLICT(thread_id, logical_id) DO UPDATE "
                "SET physical_id = excluded.physical_id, steerable = excluded.steerable WHERE active = 1",
                (*keys, str(physical_id), int(steerable)),
            )
            return TurnKey(root.thread_id, logical_id)

        return await self._transaction(track)

    async def active_root_runs(self) -> tuple[tuple[TurnKey, UUID], ...]:
        def scan(db):
            rows = db.execute(
                "SELECT turns.thread_id, logical_id, physical_id FROM turns "
                "JOIN agents ON agents.thread_id = turns.thread_id "
                "WHERE active = 1 AND agents.parent_id IS NULL AND physical_id IS NOT NULL",
            ).fetchall()
            return tuple((TurnKey(UUID(row["thread_id"]), UUID(row["logical_id"])), UUID(row["physical_id"])) for row in rows)

        return await self._transaction(scan)

    async def root_pause_state(
        self, turn: TurnKey, *, reach_boundary: bool = False,
    ) -> Literal["running", "pausing", "paused"] | None:
        keys = (str(turn.thread_id), str(turn.logical_turn_id))

        def read(db):
            if reach_boundary:
                db.execute(
                    "UPDATE root_pauses SET reached = 1 WHERE thread_id = ? AND logical_id = ? AND reached = 0",
                    keys,
                )
            row = db.execute(
                "SELECT root_pauses.reached FROM turns "
                "JOIN agents ON agents.thread_id = turns.thread_id "
                "LEFT JOIN root_pauses ON root_pauses.thread_id = turns.thread_id "
                "AND root_pauses.logical_id = turns.logical_id "
                "WHERE turns.thread_id = ? AND turns.logical_id = ? AND turns.active = 1 "
                "AND turns.physical_id IS NOT NULL AND agents.parent_id IS NULL",
                keys,
            ).fetchone()
            if row is None:
                return None
            if row[0] is None:
                return "running"
            return "paused" if row[0] else "pausing"

        return await self._transaction(read)

    async def set_root_pause(
        self, turn: TurnKey, physical_id: UUID, paused: bool,
    ) -> Literal["running", "pausing", "paused"] | None:
        keys = (str(turn.thread_id), str(turn.logical_turn_id))

        def set_pause(db):
            active = db.execute(
                "SELECT 1 FROM turns JOIN agents ON agents.thread_id = turns.thread_id "
                "WHERE turns.thread_id = ? AND logical_id = ? AND physical_id = ? "
                "AND active = 1 AND agents.parent_id IS NULL",
                (*keys, str(physical_id)),
            ).fetchone()
            if active is None:
                return None
            if not paused:
                db.execute("DELETE FROM root_pauses WHERE thread_id = ? AND logical_id = ?", keys)
                return "running"
            db.execute("INSERT OR IGNORE INTO root_pauses (thread_id, logical_id) VALUES (?, ?)", keys)
            reached = db.execute(
                "SELECT reached FROM root_pauses WHERE thread_id = ? AND logical_id = ?", keys,
            ).fetchone()[0]
            return "paused" if reached else "pausing"

        return await self._transaction(set_pause)

    async def can_steer(self, turn: TurnKey) -> bool:
        def lookup(db):
            row = db.execute(
                "SELECT steerable FROM turns WHERE thread_id = ? AND logical_id = ? AND active = 1",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).fetchone()
            return bool(row and row["steerable"])

        return await self._transaction(lookup)

    async def finish_uncontinued_sampling(self, turn: TurnKey) -> bool:
        def close_input(db):
            row = self._turn(db, turn)
            if self._same_turn_input(db, turn, row, None):
                return False
            db.execute(
                "UPDATE turns SET steerable = 0 WHERE thread_id = ? AND logical_id = ?",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            )
            return True

        return await self._transaction(close_input)

    async def mark_launch_time(self, turn: TurnKey, run_id: UUID, started: datetime) -> None:
        def update(db):
            db.execute(
                "UPDATE launches SET started_at = COALESCE(started_at, ?) "
                "WHERE thread_id = ? AND logical_id = ? AND run_id = ?",
                (started.isoformat(), str(turn.thread_id), str(turn.logical_turn_id), str(run_id)),
            )

        await self._transaction(update)

    async def latest_approval_for_turn(self, turn: TurnKey) -> ApprovalPause | None:
        def read(db):
            row = db.execute(
                "SELECT * FROM collaboration_approvals WHERE thread_id = ? AND logical_id = ? "
                "ORDER BY generation DESC LIMIT 1",
                (str(turn.thread_id), str(turn.logical_turn_id)),
            ).fetchone()
            return self._pause(row) if row is not None else None

        return await self._transaction(read)

    async def activity_for_agent(self, agent: AgentId) -> tuple[TaskEvent, ...]:
        def project(db):
            self._member(db, agent)
            rows = db.execute(
                """
                SELECT mailbox.*, source.path AS source_path, target.path AS target_path
                FROM mailbox
                JOIN agents source ON source.thread_id = mailbox.sender
                JOIN agents target ON target.thread_id = mailbox.recipient
                WHERE sender = ? OR recipient = ?
                ORDER BY sequence
                """,
                (str(agent.thread_id), str(agent.thread_id)),
            ).fetchall()
            events = []
            for row in rows:
                outward = row["sender"] == str(agent.thread_id)
                events.append(TaskEvent(
                    action="reported" if row["kind"] == MessageKind.RESULT else ("consumed" if row["consumed"] else "queued"),
                    time=datetime.fromisoformat(row["accepted_at"]), messageId=row["message_id"], eventId=str(uuid5(UUID(row["sender"]), row["message_id"])), sourceAgentPath=row["source_path"], targetAgentPath=row["target_path"], direction="outgoing" if outward else "incoming", logicalTurnId=UUID(row["assigned_turn"]) if row["assigned_turn"] else None, sequence=row["sequence"],
                ))
            return tuple(events)

        return await self._transaction(project)

    async def completion_activity(self, initiator: AgentId) -> tuple[TaskEvent, ...]:
        def project(db):
            self._member(db, initiator)
            rows = db.execute(
                """
                SELECT launches.*, agents.path AS agent_path
                FROM launches JOIN agents ON agents.thread_id = launches.thread_id
                JOIN turns origin ON origin.thread_id = launches.initiator
                                   AND origin.logical_id = launches.parent_turn_id
                WHERE launches.initiator = ? AND launches.status = 'completed'
                  AND launches.finished_at IS NOT NULL AND agents.team_id = ?
                ORDER BY launches.finished_at, launches.rowid
                """,
                (str(initiator.thread_id), str(initiator.team_id)),
            ).fetchall()
            return tuple(TaskEvent(
                action="completed", time=datetime.fromisoformat(row["finished_at"]),
                event_id=str(uuid5(UUID(row["logical_id"]), "completion-activity")),
                source_agent_path=row["agent_path"], target_agent_path=str(initiator.path),
                direction="incoming", logical_turn_id=UUID(row["logical_id"]),
                initiating_turn_id=UUID(row["parent_turn_id"]), run_id=UUID(row["run_id"]),
            ) for row in rows if row["run_id"] is not None)

        return await self._transaction(project)

    async def superseded_interrupts(self, child: AgentId) -> tuple[str, ...]:
        def read(db):
            self._member(db, child)
            rows = db.execute(
                "SELECT interrupts FROM collaboration_approvals WHERE thread_id = ? "
                "AND state = 'superseded' ORDER BY rowid",
                (str(child.thread_id),),
            ).fetchall()
            return tuple(identity for row in rows for identity in json.loads(row["interrupts"]))

        return await self._transaction(read)

    @staticmethod
    def namespace(parent: UUID) -> tuple[str, str]:
        return ("subagent_tasks", str(parent))

    @staticmethod
    def lock(parent: UUID) -> Lock:
        return _locks.setdefault(parent, Lock())

    async def read(self, parent: UUID, task: UUID) -> TaskRecord | None:
        item = await self.store.aget(self.namespace(parent), str(task))
        return None if item is None else TaskRecord.model_validate(item.value)

    async def list(self, parent: UUID, *, open_only: bool = False) -> list[TaskRecord]:
        namespace = self.namespace(parent)
        if open_only:
            batches = await gather(*(
                self.store.asearch(namespace, filter={"status": status}, limit=MAX_OPEN_TASKS)
                for status in OPEN_TASK_STATUSES
            ))
            results = [item for batch in batches for item in batch]
        else:
            results = []
            while True:
                page = await self.store.asearch(namespace, limit=100, offset=len(results))
                results.extend(page)
                if len(page) < 100:
                    break
        return [TaskRecord.model_validate(item.value) for item in results]

    async def save(self, task: TaskRecord) -> None:
        await self.store.aput(
            self.namespace(task.parent_thread_id), str(task.id), task.model_dump(mode="json"),
        )

    def review_writer(self, task: TaskRecord):
        from src.agent.middleware.task_sessions import presentation_write

        @presentation_write
        async def capture(text: str):
            async with timeout(1), self.lock(task.parent_thread_id):
                active = await self.read(task.parent_thread_id, task.id)
                if (
                    active
                    and active.dispatch_id == task.dispatch_id
                    and active.status in {"starting", "running"}
                    and (not active.events or (active.events[-1].action, active.events[-1].text) != ("reviewing", text))
                ):
                    await self.save(active.record("reviewing", text))

        return capture

    @staticmethod
    def progress_key(task: TaskRecord) -> tuple[tuple[str, str], str]:
        return ("subagent_transcripts", str(task.id)), str(task.dispatch_id)

    def progress_writer(self, task: TaskRecord):
        from src.agent.middleware.task_sessions import presentation_write

        namespace, key = self.progress_key(task)
        lock = Lock()
        messages = []

        @presentation_write
        async def capture(updates):
            nonlocal messages
            async with lock:
                messages = add_messages(messages, updates)
                await self.store.aput(namespace, key, {
                    "messages": [message.model_dump(mode="json") for message in messages],
                }, index=False)

        return capture

    async def read_progress(self, task: TaskRecord) -> list[dict]:
        item = await self.store.aget(*self.progress_key(task))
        return item.value["messages"] if item is not None else []

    async def clear_progress(self, task: TaskRecord) -> None:
        from src.agent.middleware.task_sessions import presentation_write

        await presentation_write(self.store.adelete)(*self.progress_key(task))

    async def reserve(self, task: TaskRecord) -> bool:
        async with self.lock(task.parent_thread_id):
            if await self.read(task.parent_thread_id, task.id) is not None:
                return False
            if len(await self.list(task.parent_thread_id, open_only=True)) >= MAX_OPEN_TASKS:
                return False
            await self.save(task)
            return True


def _visible_text(message: AIMessage | HumanMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return "\n".join(
        item if isinstance(item, str) else item["text"]
        for item in content
        if isinstance(item, str) or (
            isinstance(item, dict) and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        )
    )


_USER_REFERENCE_PREFIX = "Original user text for reference in your assigned work:\n\n"
_USER_REFERENCE_SUFFIX = "\n\nAssignment for you from the delegating agent:\n\n"


def latest_user_reference(
    messages: Sequence[BaseMessage], *, include_forwarded: bool = False,
) -> str | None:
    for message in reversed(messages):
        if not isinstance(message, HumanMessage):
            continue
        extra = message.additional_kwargs
        mail = extra.get("collaboration_mail")
        if "collaboration_history" in extra:
            continue
        if mail is not None:
            if not isinstance(mail, dict):
                continue
            kind = mail.get("kind")
            if kind in (MessageKind.DISPATCH, MessageKind.FOLLOWUP) and include_forwarded:
                length = mail.get("user_reference_length")
                body = _visible_text(message)
                start = len(_USER_REFERENCE_PREFIX)
                if (
                    type(length) is int and length > 0
                    and body.startswith(_USER_REFERENCE_PREFIX)
                    and body.startswith(_USER_REFERENCE_SUFFIX, start + length)
                ):
                    return body[start:start + length]
                return None
            if kind != MessageKind.STEER:
                continue
        text = _visible_text(message)
        return text if text.strip() else None
    return None


def assignment_with_latest_user_text(
    messages: Sequence[BaseMessage], assignment: str,
) -> tuple[str, int] | None:
    text = latest_user_reference(messages, include_forwarded=True)
    if text is None:
        return None
    return f"{_USER_REFERENCE_PREFIX}{text}{_USER_REFERENCE_SUFFIX}{assignment}", len(text)


def delegated_messages(
    messages: Sequence[BaseMessage], description: str, *, mode: Literal["fork", "isolated"],
) -> list[dict[str, str]]:
    shared: list[dict[str, str]] = []
    if mode == "fork":
        for message in messages:
            if not isinstance(message, (HumanMessage, AIMessage)):
                continue
            content = _visible_text(message)
            if content.strip():
                shared.append({
                    "role": "user" if isinstance(message, HumanMessage) else "assistant",
                    "content": content,
                })
    return [*shared, {"role": "user", "content": description}]
