from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from src.agent.subagents.collaboration.tasks import (
    MailboxMessage,
    MessageKind,
    SteerError,
    TaskRepository,
)


async def test_steer_is_bound_to_the_current_root_and_retry_is_idempotent(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "steer.sqlite")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    child = await repository.reserve_spawn(root, "child", uuid4(), uuid4())
    await repository.commit_spawn(child)
    await repository.reserve_turn(child, uuid4())
    root_turn = await repository.reserve_turn(root, uuid4())
    message_id = uuid4()
    steer = await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")
    assert steer.message.kind is MessageKind.STEER
    assert steer == await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")
    with pytest.raises(SteerError, match="steerMessageConflict"):
        await repository.enqueue_steer(root, root_turn, message_id, "Other content")
    with pytest.raises(SteerError, match="steerUnavailable"):
        await repository.enqueue_steer(child, root_turn, uuid4(), "Denied")
    await repository.finalize_turn(root_turn)
    next_turn = await repository.reserve_turn(root, uuid4())
    with pytest.raises(SteerError, match="steerStaleTurn"):
        await repository.enqueue_steer(root, root_turn, uuid4(), "Unsent")
    assert not await repository.has_steer(next_turn)
    assert steer == await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")


async def test_checkpoint_confirmation_survives_reopening_coordination_store(tmp_path):
    path = tmp_path / "restart.sqlite"
    first = TaskRepository(InMemoryStore(), coordination_path=path)
    await first.initialize_coordination()
    workspace = uuid4()
    root = await first.register_team(uuid4(), workspace, 2)
    child = await first.reserve_spawn(root, "child", uuid4(), uuid4())
    await first.commit_spawn(child)
    turn = await first.reserve_turn(child, uuid4())
    msg = MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "Persisted")
    received = await first.enqueue(msg)
    assert (await first.assign_pending(turn)).entries == (received,)
    previous = await first.begin_sample(turn, through=received.sequence)
    assert await first.admit_tool(previous, "old", action_key="external-action") == "admitted"
    reopened = TaskRepository(InMemoryStore(), coordination_path=path)
    await reopened.initialize_coordination()
    assert await reopened.agent_for_thread(child.thread_id) == child
    assert await reopened.enqueue(msg) == received
    assert (await reopened.assign_pending(turn)).entries == (received,)
    await reopened.ack_checkpoint(turn, (received.sequence,))
    assert not (await reopened.assign_pending(turn)).entries
    assert await reopened.admit_tool(previous, "different", action_key="external-action") == "result_unknown"
    with pytest.raises(PermissionError):
        await reopened.register_team(root.thread_id, workspace, 3)
