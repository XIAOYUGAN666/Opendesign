from __future__ import annotations

import asyncio
import inspect
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from app.agent.runtime.task_system import AgentTask, AgentTaskStore
from app.agent.runtime.team import AgentTeamStore
from app.agent.tools.tasks import TaskExecutor

TeammateTaskStatus = Literal["completed", "failed"]


@dataclass(frozen=True, slots=True)
class TeammateExecutionContext:
    thread_id: str
    teammate: str
    task: AgentTask
    cwd: Path | None
    state: dict[str, Any]


@dataclass(frozen=True, slots=True)
class TeammateTaskRunResult:
    status: TeammateTaskStatus
    summary: str


class TeammateExecutor(Protocol):
    def run(self, context: TeammateExecutionContext) -> TeammateTaskRunResult | str:
        ...


class TaskExecutorTeammateExecutor:
    def __init__(self, executor: TaskExecutor) -> None:
        self.executor = executor

    def run(self, context: TeammateExecutionContext) -> TeammateTaskRunResult:
        summary = _run_coro_sync(
            self.executor.arun(
                self._description(context),
                context.state,
            )
        )
        return TeammateTaskRunResult(status="completed", summary=str(summary or "").strip())

    def _description(self, context: TeammateExecutionContext) -> str:
        task = context.task
        parts = [
            f"Task {task.id}: {task.subject}",
        ]
        if context.cwd is not None:
            parts.append(f"Execution cwd: {context.cwd}")
        if task.description:
            parts.append(task.description)
        return "\n\n".join(parts)


class TeammateTaskRunner:
    def __init__(
        self,
        *,
        task_store: AgentTaskStore,
        team_store: AgentTeamStore,
        execution_cwd: str | Path | None = None,
        executor: TeammateExecutor,
    ) -> None:
        self.task_store = task_store
        self.team_store = team_store
        self.execution_cwd = Path(execution_cwd) if execution_cwd is not None else None
        self.executor = executor

    def can_run_task(self, task: AgentTask) -> bool:
        return True

    def run_claimed_task(
        self,
        *,
        thread_id: str,
        teammate: str,
        task: AgentTask,
    ) -> TeammateTaskRunResult:
        cwd = self.execution_cwd
        context = TeammateExecutionContext(
            thread_id=thread_id,
            teammate=teammate,
            task=task,
            cwd=cwd,
            state=self._state_for_context(
                thread_id=thread_id,
                teammate=teammate,
                task=task,
                cwd=cwd,
            ),
        )
        try:
            raw_result = self.executor.run(context)
            if inspect.isawaitable(raw_result):
                raw_result = _run_coro_sync(raw_result)
            result = self._normalize_result(raw_result)
            if result.status == "completed":
                self.task_store.complete_task(task.id)
                self.team_store.mark_member(
                    thread_id=thread_id,
                    name=teammate,
                    status="idle",
                )
                self.team_store.send_message(
                    thread_id=thread_id,
                    from_agent=teammate,
                    to_agent="lead",
                    content=result.summary or f"Completed task {task.id}",
                    msg_type="task_completed",
                    metadata=self._metadata(task=task, teammate=teammate, cwd=cwd),
                )
                return result

            self._mark_failed(
                thread_id=thread_id,
                teammate=teammate,
                task=task,
                cwd=cwd,
                error=result.summary or "Teammate runner reported failure",
            )
            return result
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            self._mark_failed(
                thread_id=thread_id,
                teammate=teammate,
                task=task,
                cwd=cwd,
                error=error,
            )
            return TeammateTaskRunResult(status="failed", summary=error)

    def _state_for_context(
        self,
        *,
        thread_id: str,
        teammate: str,
        task: AgentTask,
        cwd: Path | None,
    ) -> dict[str, Any]:
        state = {
            "team_agent_name": teammate,
            "team_thread_id": thread_id,
            "team_current_task_id": task.id,
            "agent_tasks": [task.to_dict() for task in self.task_store.list_tasks()],
        }
        if cwd is not None:
            state["execution_cwd"] = str(cwd)
        return state

    def _normalize_result(self, result: TeammateTaskRunResult | str) -> TeammateTaskRunResult:
        if isinstance(result, TeammateTaskRunResult):
            return result
        return TeammateTaskRunResult(status="completed", summary=str(result or "").strip())

    def _metadata(
        self,
        *,
        task: AgentTask,
        teammate: str,
        cwd: Path | None,
    ) -> dict[str, str]:
        metadata = {
            "task_id": task.id,
            "owner": teammate,
            "protocol": "teammate_runner",
        }
        if cwd is not None:
            metadata["cwd"] = str(cwd)
        return metadata

    def _mark_failed(
        self,
        *,
        thread_id: str,
        teammate: str,
        task: AgentTask,
        cwd: Path | None,
        error: str,
    ) -> None:
        self.task_store.fail_task(task.id, error=error)
        self.team_store.mark_member(
            thread_id=thread_id,
            name=teammate,
            status="failed",
            error=error,
        )
        self.team_store.send_message(
            thread_id=thread_id,
            from_agent=teammate,
            to_agent="lead",
            content=error,
            msg_type="task_failed",
            metadata=self._metadata(task=task, teammate=teammate, cwd=cwd),
        )


def _run_coro_sync(awaitable: Any) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(awaitable)

    result: dict[str, Any] = {}
    error: dict[str, BaseException] = {}

    def runner() -> None:
        try:
            result["value"] = asyncio.run(awaitable)
        except BaseException as exc:  # noqa: BLE001 - bridge errors to caller thread.
            error["value"] = exc

    thread = threading.Thread(target=runner, name="opendesign-teammate-runner-async")
    thread.start()
    thread.join()
    if error:
        raise error["value"]
    return result.get("value")
