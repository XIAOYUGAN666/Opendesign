from __future__ import annotations

from pathlib import Path

from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.team import AgentTeamManager, AgentTeamStore, TeamIdleLoopService
from app.agent.runtime.teammate_runner import (
    TeammateExecutionContext,
    TeammateTaskRunner,
    TeammateTaskRunResult,
)


class RecordingExecutor:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.contexts: list[TeammateExecutionContext] = []

    def run(self, context: TeammateExecutionContext) -> TeammateTaskRunResult:
        self.contexts.append(context)
        if self.fail:
            raise RuntimeError("teammate exploded")
        return TeammateTaskRunResult(
            status="completed",
            summary=f"completed in {context.cwd}",
        )


def _manager_with_runner(
    tmp_path: Path,
    *,
    executor: RecordingExecutor,
) -> tuple[AgentTaskStore, AgentTeamManager]:
    task_store = AgentTaskStore(tmp_path / "tasks.sqlite")
    team_store = AgentTeamStore(tmp_path / "team.sqlite")
    runner = TeammateTaskRunner(
        task_store=task_store,
        team_store=team_store,
        execution_cwd=tmp_path,
        executor=executor,
    )
    manager = AgentTeamManager(
        runner.team_store,
        task_store=task_store,
        teammate_runner=runner,
    )
    manager.spawn_teammate(
        thread_id="thread-a",
        name="alice",
        role="backend",
        prompt="Implement the task.",
    )
    return task_store, manager


def test_idle_loop_runs_claimed_task_without_worktree_binding(tmp_path: Path) -> None:
    executor = RecordingExecutor()
    task_store, manager = _manager_with_runner(
        tmp_path,
        executor=executor,
    )
    task = task_store.create_task(subject="run teammate task")
    idle_loop = TeamIdleLoopService(manager)

    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    stored = task_store.get_task(task.id)
    assert step.should_stop is False
    assert stored.status == "completed"
    assert stored.owner == "alice"
    assert len(executor.contexts) == 1
    context = executor.contexts[0]
    assert context.thread_id == "thread-a"
    assert context.teammate == "alice"
    assert context.task.id == task.id
    assert context.cwd == tmp_path
    assert context.state["execution_cwd"] == str(tmp_path)
    assert "execution_worktree" not in context.state
    assert context.state["team_current_task_id"] == task.id
    notifications = manager.collect_notifications(thread_id="thread-a")
    assert "task_claimed" in notifications[0]
    assert "task_completed" in notifications[1]


def test_runner_failure_marks_task_and_teammate_failed(tmp_path: Path) -> None:
    executor = RecordingExecutor(fail=True)
    task_store, manager = _manager_with_runner(
        tmp_path,
        executor=executor,
    )
    task = task_store.create_task(subject="fail safely")
    idle_loop = TeamIdleLoopService(manager)

    step = idle_loop.process_once(thread_id="thread-a", teammate="alice")

    stored = task_store.get_task(task.id)
    member = manager.store.get_member("thread-a", "alice")
    assert step.should_stop is True
    assert stored.status == "failed"
    assert stored.owner == "alice"
    assert member.status == "failed"
    assert "teammate exploded" in member.error
    notifications = manager.collect_notifications(thread_id="thread-a")
    assert "task_failed" in notifications[-1]
    assert "teammate exploded" in notifications[-1]
