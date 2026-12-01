import asyncio
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from src.agent.subagents.collaboration.tasks import (
    AgentPath,
    MailboxMessage,
    MessageKind,
    TaskRepository,
)


@pytest.fixture
async def team(tmp_path):
    path = tmp_path / "coordination.sqlite3"
    first = TaskRepository(InMemoryStore(), coordination_path=path)
    second = TaskRepository(InMemoryStore(), coordination_path=path)
    await first.initialize_coordination()
    root = await first.register_team(uuid4(), uuid4(), 1)
    return first, second, root


async def spawn(repo, parent, name):
    child = await repo.reserve_spawn(parent, name, uuid4(), uuid4())
    await repo.commit_spawn(child)
    return child


async def test_spawn_reservation_converges(team):
    first, second, root = team
    intent = uuid4()
    a, b = await asyncio.gather(
        first.reserve_spawn(root, "review", intent, uuid4()),
        second.reserve_spawn(root, "review", intent, uuid4()),
    )
    assert a == b
    assert a.path == AgentPath.parse("/root/review")
    assert await second.reserve_spawn(root, "review", uuid4(), uuid4()) == "path_conflict"
    assert await first.release_spawn(a)
    replacement = await second.reserve_spawn(root, "review", uuid4(), uuid4())
    assert replacement and replacement != a
    assert not await first.release_spawn(a)
    await second.commit_spawn(replacement)
    assert not await first.release_spawn(replacement)


async def test_tree_budget_reuses_active_turn(team):
    first, second, root = team
    await first.reserve_turn(root, uuid4())
    a = await spawn(first, root, "a")
    b = await spawn(first, a, "b")
    c = await spawn(first, root, "c")
    a_turn, b_turn, c_turn = await asyncio.gather(
        first.reserve_turn(a, uuid4()),
        second.reserve_turn(b, uuid4()),
        second.reserve_turn(c, uuid4()),
    )
    assert a_turn and b_turn and c_turn
    assert await second.reserve_spawn(root, "d", uuid4(), uuid4()) == "capacity_unavailable"
    assert await second.reserve_turn(a, uuid4()) == a_turn
    await first.enqueue(MailboxMessage(uuid4(), root, b, MessageKind.MESSAGE, "queue only"))
    await first.finalize_turn(b_turn)
    assert await second.reserve_spawn(root, "d", uuid4(), uuid4()) is not None


async def test_mail_batch_preserves_attribution(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    observer = await spawn(first, root, "observer")
    first_parent, second_parent, first_root, second_root = (uuid4() for _ in range(4))
    one = MailboxMessage(uuid4(), root, worker, MessageKind.FOLLOWUP, "first", first_parent, first_root, "high")
    two = MailboxMessage(uuid4(), observer, worker, MessageKind.FOLLOWUP, "second", second_parent, second_root)
    await first.enqueue(one)
    await second.enqueue(two)
    turn = await first.reserve_turn(worker, uuid4())
    batch = await second.assign_pending(turn)
    assert tuple(entry.message for entry in batch.entries) == (one, two)
    assert batch.initiating_agent == root
    assert batch.parent_turn_id is None
    assert batch.root_turn_id == first_root
    assert batch.reasoning_effort is None


async def test_checkpoint_replay_preserves_message_identity(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    mail = MailboxMessage(uuid4(), root, worker, MessageKind.MESSAGE, "read only")
    accepted = await first.enqueue(mail)
    assert await second.enqueue(mail) == accepted
    turn = await first.reserve_turn(worker, uuid4())
    assigned = await first.assign_pending(turn)
    assert assigned.entries == (accepted,)
    assert await second.assign_pending(turn) == assigned
    await second.ack_checkpoint(turn, (accepted.sequence,))
    assert (await first.assign_pending(turn)).entries == ()
    assert await first.enqueue(mail) == accepted


async def test_dispatch_and_mail_have_one_order(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    turn = await first.reserve_turn(worker, uuid4())
    sample = await first.begin_sample(turn)
    assert await first.admit_tool(sample, "call-1") == "admitted"
    await second.enqueue(MailboxMessage(uuid4(), root, worker, MessageKind.FOLLOWUP, "reconsider"))
    assert await first.admit_tool(sample, "call-2") == "superseded"
    assert await second.admit_tool(sample, "call-1") == "already_admitted"
    batch = await first.assign_pending(turn)
    next_sample = await first.begin_sample(turn, through=batch.entries[-1].sequence)
    assert await first.admit_tool(sample, "late") == "superseded"
    assert await first.admit_tool(next_sample, "updated") == "admitted"


async def test_distinct_call_id_cannot_repeat_unknown_effect(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    sample = await first.begin_sample(await first.reserve_turn(worker, uuid4()))
    assert await first.admit_tool(sample, "original", action_key="effect") == "admitted"
    assert await second.admit_tool(sample, "same-effect", action_key="effect") == "result_unknown"
    assert await second.admit_tool(sample, "separate-effect", action_key="other") == "admitted"
    await second.complete_tool(sample.turn, "original")
    assert await first.admit_tool(sample, "explicit-repeat", action_key="effect") == "admitted"


async def test_message_identity_cannot_be_reused_or_cross_teams(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    foreign = await second.register_team(uuid4(), uuid4(), 1)
    message_id = uuid4()
    await first.enqueue(MailboxMessage(message_id, root, worker, MessageKind.MESSAGE, "once"))
    with pytest.raises(ValueError, match="identity"):
        await second.enqueue(MailboxMessage(message_id, root, worker, MessageKind.MESSAGE, "changed"))
    with pytest.raises(PermissionError):
        await first.enqueue(MailboxMessage(uuid4(), foreign, worker, MessageKind.MESSAGE, "foreign"))


async def test_unknown_result_blocks_repetition_after_turn_restart(team):
    first, second, root = team
    worker = await spawn(first, root, "worker")
    turn = await first.reserve_turn(worker, uuid4())
    sample = await first.begin_sample(turn)
    assert await first.admit_tool(sample, "call-1", action_key="write") == "admitted"
    await first.finalize_turn(turn)
    next_turn = await second.reserve_turn(worker, uuid4())
    next_sample = await second.begin_sample(next_turn)
    assert await second.admit_tool(next_sample, "call-2", action_key="write") == "result_unknown"
    await second.complete_tool(turn, "call-1")
    assert await second.admit_tool(next_sample, "call-2", action_key="write") == "admitted"


async def test_result_mail_keeps_original_parent_and_root_accepts_queue_only(team):
    first, second, root = team
    parent = await spawn(first, root, "parent")
    child = await spawn(first, parent, "child")
    result = MailboxMessage(uuid4(), child, parent, MessageKind.RESULT, "complete")
    assert (await first.enqueue(result)).message == result
    with pytest.raises(PermissionError):
        await second.enqueue(MailboxMessage(uuid4(), child, root, MessageKind.RESULT, "readdressed"))
    with pytest.raises(PermissionError):
        await second.enqueue(MailboxMessage(uuid4(), parent, root, MessageKind.FOLLOWUP, "start"))
    note = MailboxMessage(uuid4(), child, root, MessageKind.MESSAGE, "status")
    assert (await first.enqueue(note)).message == note
