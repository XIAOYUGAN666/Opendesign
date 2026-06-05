from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.agent.runtime.task_system import AgentTaskStore


def test_task_store_creates_lists_and_gets_persisted_tasks(tmp_path: Path) -> None:
    db_path = tmp_path / "tasks.sqlite"
    store = AgentTaskStore(db_path)

    task = store.create_task(
        subject="setup database schema",
        description="Create the tables needed by the API.",
        blocked_by=["task-missing"],
    )

    assert task.id.startswith("task_")
    assert task.subject == "setup database schema"
    assert task.description == "Create the tables needed by the API."
    assert task.status == "pending"
    assert task.owner is None
    assert task.blocked_by == ["task-missing"]

    restored_store = AgentTaskStore(db_path)
    restored = restored_store.get_task(task.id)
    listed = restored_store.list_tasks()

    assert restored == task
    assert listed == [task]


def test_task_store_binds_worktree_without_claiming_task(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = store.create_task(subject="implement worktree runner")

    result = store.bind_worktree(task.id, worktree="feature-a")

    assert result.ok is True
    assert result.status == "bound"
    assert result.task is not None
    assert result.task.worktree == "feature-a"
    assert result.task.status == "pending"
    assert result.task.owner is None
    restored = AgentTaskStore(tmp_path / "tasks.sqlite").get_task(task.id)
    assert restored.worktree == "feature-a"
    assert restored.status == "pending"


def test_task_store_blocks_claim_until_dependencies_complete_and_reports_unblocked(
    tmp_path: Path,
) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    schema = store.create_task(subject="setup schema")
    endpoints = store.create_task(
        subject="create API endpoints",
        blocked_by=[schema.id],
    )
    tests = store.create_task(subject="write tests", blocked_by=[endpoints.id])

    blocked_claim = store.claim_task(endpoints.id, owner="agent-a")

    assert blocked_claim.ok is False
    assert blocked_claim.status == "blocked"
    assert blocked_claim.blocked_by == [schema.id]

    schema_claim = store.claim_task(schema.id, owner="agent-a")
    assert schema_claim.ok is True
    assert schema_claim.task is not None
    assert schema_claim.task.status == "in_progress"
    assert schema_claim.task.owner == "agent-a"

    schema_complete = store.complete_task(schema.id)

    assert schema_complete.ok is True
    assert schema_complete.task is not None
    assert schema_complete.task.status == "completed"
    assert schema_complete.unblocked_task_ids == [endpoints.id]
    assert store.can_start(endpoints.id) is True
    assert store.can_start(tests.id) is False


def test_task_store_lists_only_unowned_unblocked_pending_tasks(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    ready = store.create_task(subject="ready for teammate")
    blocked = store.create_task(
        subject="blocked task",
        blocked_by=["missing-dependency"],
    )
    claimed = store.create_task(subject="already claimed")
    completed = store.create_task(subject="already completed")
    store.claim_task(claimed.id, owner="agent-a")
    store.claim_task(completed.id, owner="agent-a")
    store.complete_task(completed.id)

    claimable = store.list_claimable_tasks()

    assert [task.id for task in claimable] == [ready.id]
    assert blocked.id not in [task.id for task in claimable]
    assert claimed.id not in [task.id for task in claimable]
    assert completed.id not in [task.id for task in claimable]


def test_task_store_claim_rejects_pending_task_with_existing_owner(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "tasks.sqlite"
    store = AgentTaskStore(db_path)
    task = store.create_task(subject="legacy owned pending task")
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE agent_tasks SET owner = ? WHERE id = ?",
            ("agent-a", task.id),
        )

    result = store.claim_task(task.id, owner="agent-b")
    stored = store.get_task(task.id)

    assert result.ok is False
    assert result.status == "owned"
    assert result.task is not None
    assert result.task.owner == "agent-a"
    assert stored.status == "pending"
    assert stored.owner == "agent-a"


def test_task_store_complete_requires_in_progress_task(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    pending = store.create_task(subject="pending task")

    result = store.complete_task(pending.id)

    assert result.ok is False
    assert result.status == "invalid_status"
    assert result.task is not None
    assert result.task.status == "pending"


def test_task_store_claim_is_atomic_for_competing_owners(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = store.create_task(subject="single owner task")

    def claim(owner: str):
        return AgentTaskStore(tmp_path / "tasks.sqlite").claim_task(task.id, owner=owner)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(claim, ["agent-a", "agent-b"]))

    successful = [result for result in results if result.ok]
    rejected = [result for result in results if not result.ok]
    stored = store.get_task(task.id)

    assert len(successful) == 1
    assert len(rejected) == 1
    assert rejected[0].status == "unavailable"
    assert stored.status == "in_progress"
    assert stored.owner == successful[0].task.owner
