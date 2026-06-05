from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.worktrees import WorktreeManager, validate_worktree_name


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "tests@example.invalid")
    _git(repo, "config", "user.name", "OpenDesign Tests")
    (repo / "README.md").write_text("# fixture\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "initial")


@pytest.mark.parametrize("name", ["feature-a", "review_2", "bug.fix"])
def test_validate_worktree_name_accepts_safe_names(name: str) -> None:
    assert validate_worktree_name(name) == name


@pytest.mark.parametrize(
    "name",
    ["", ".", "..", "../feature", "feature/name", r"feature\name", "has space", "x" * 65],
)
def test_validate_worktree_name_rejects_unsafe_names(name: str) -> None:
    with pytest.raises(ValueError):
        validate_worktree_name(name)


def test_worktree_manager_creates_and_binds_task_worktree(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    worktree_root = tmp_path / "worktrees"
    _init_repo(repo)
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = store.create_task(subject="run isolated teammate")
    manager = WorktreeManager(
        repo_root=repo,
        worktree_root=worktree_root,
        task_store=store,
    )

    result = manager.create_worktree("feature-a", task_id=task.id)

    assert result.ok is True
    assert result.path == worktree_root / "feature-a"
    assert result.task_id == task.id
    assert (worktree_root / "feature-a" / "README.md").exists()
    assert store.get_task(task.id).worktree == "feature-a"
    assert manager.resolve_task_cwd(store.get_task(task.id)) == (
        worktree_root / "feature-a"
    ).resolve()
    events = [
        json.loads(line)
        for line in (worktree_root / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert events[-1]["event"] == "worktree_created"
    assert events[-1]["task_id"] == task.id


def test_worktree_manager_requires_existing_worktree_before_binding(tmp_path: Path) -> None:
    store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = store.create_task(subject="needs cwd")
    manager = WorktreeManager(
        repo_root=tmp_path / "repo",
        worktree_root=tmp_path / "worktrees",
        task_store=store,
    )

    result = manager.bind_task_to_worktree(task.id, "missing")

    assert result.ok is False
    assert result.status == "missing_worktree"
    assert store.get_task(task.id).worktree is None
