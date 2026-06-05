from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.agent.runtime.task_system import AgentTask, AgentTaskStore

_WORKTREE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@dataclass(frozen=True, slots=True)
class WorktreeOperationResult:
    ok: bool
    status: str
    name: str = ""
    path: Path | None = None
    branch: str = ""
    task_id: str = ""
    message: str = ""


def validate_worktree_name(name: str) -> str:
    clean = str(name or "").strip()
    if clean in {"", ".", ".."} or _WORKTREE_NAME_RE.fullmatch(clean) is None:
        msg = (
            "Worktree name must be 1-64 characters and use only letters, "
            "numbers, dot, underscore, or hyphen"
        )
        raise ValueError(msg)
    return clean


class WorktreeManager:
    def __init__(
        self,
        *,
        repo_root: str | Path,
        worktree_root: str | Path,
        task_store: AgentTaskStore,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.worktree_root = Path(worktree_root).resolve()
        self.task_store = task_store

    @property
    def events_path(self) -> Path:
        return self.worktree_root / "events.jsonl"

    def worktree_path(self, name: str) -> Path:
        clean = validate_worktree_name(name)
        path = (self.worktree_root / clean).resolve()
        try:
            path.relative_to(self.worktree_root)
        except ValueError as exc:
            raise ValueError("Worktree path escaped the configured worktree root") from exc
        return path

    def resolve_task_cwd(self, task: AgentTask) -> Path | None:
        if not task.worktree:
            return None
        path = self.worktree_path(task.worktree)
        if not path.is_dir():
            return None
        return path.resolve()

    def create_worktree(
        self,
        name: str,
        *,
        task_id: str = "",
    ) -> WorktreeOperationResult:
        clean = validate_worktree_name(name)
        path = self.worktree_path(clean)
        branch = f"wt/{clean}"
        if path.exists():
            return WorktreeOperationResult(
                ok=False,
                status="exists",
                name=clean,
                path=path,
                branch=branch,
                task_id=task_id,
                message=f"Worktree already exists: {path}",
            )
        if not (self.repo_root / ".git").exists():
            return WorktreeOperationResult(
                ok=False,
                status="missing_repo",
                name=clean,
                path=path,
                branch=branch,
                task_id=task_id,
                message=f"Git repo not found: {self.repo_root}",
            )

        self.worktree_root.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(
            ["git", "worktree", "add", str(path), "-b", branch, "HEAD"],
            cwd=self.repo_root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if completed.returncode != 0:
            message = (completed.stderr or completed.stdout or "").strip()
            return WorktreeOperationResult(
                ok=False,
                status="git_failed",
                name=clean,
                path=path,
                branch=branch,
                task_id=task_id,
                message=message or f"git worktree add failed for {clean}",
            )

        if task_id:
            bind_result = self.task_store.bind_worktree(task_id, worktree=clean)
            if not bind_result.ok:
                return WorktreeOperationResult(
                    ok=False,
                    status=bind_result.status,
                    name=clean,
                    path=path,
                    branch=branch,
                    task_id=task_id,
                    message=bind_result.message,
                )

        self._append_event(
            "worktree_created",
            name=clean,
            path=str(path),
            branch=branch,
            task_id=task_id,
        )
        return WorktreeOperationResult(
            ok=True,
            status="created",
            name=clean,
            path=path,
            branch=branch,
            task_id=task_id,
            message=f"Created worktree {clean} at {path}",
        )

    def bind_task_to_worktree(
        self,
        task_id: str,
        name: str,
    ) -> WorktreeOperationResult:
        clean = validate_worktree_name(name)
        path = self.worktree_path(clean)
        if not path.is_dir():
            return WorktreeOperationResult(
                ok=False,
                status="missing_worktree",
                name=clean,
                path=path,
                task_id=task_id,
                message=f"Worktree does not exist: {path}",
            )
        result = self.task_store.bind_worktree(task_id, worktree=clean)
        if not result.ok:
            return WorktreeOperationResult(
                ok=False,
                status=result.status,
                name=clean,
                path=path,
                task_id=task_id,
                message=result.message,
            )
        self._append_event(
            "task_bound",
            name=clean,
            path=str(path),
            task_id=task_id,
        )
        return WorktreeOperationResult(
            ok=True,
            status="bound",
            name=clean,
            path=path,
            task_id=task_id,
            message=f"Bound task {task_id} to worktree {clean}",
        )

    def _append_event(self, event: str, **payload: str) -> None:
        self.worktree_root.mkdir(parents=True, exist_ok=True)
        record = {
            "event": event,
            "created_at": datetime.now(UTC).isoformat(),
            **payload,
        }
        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            handle.write("\n")
