from uuid import uuid4

import pytest

from src.agent.subagents.collaboration.tasks import (
    AgentId,
    AgentPath,
    MessageKind,
    SampleKey,
    TurnKey,
    WaitOutcome,
)


def test_agent_path_absolute_and_relative_addresses():
    root = AgentPath.parse("/root")
    reviewer = root.resolve("reviewer")

    assert root.is_root
    assert str(reviewer) == "/root/reviewer"
    assert not reviewer.is_root
    assert str(reviewer.resolve("reader_2/note")) == "/root/reviewer/reader_2/note"
    assert reviewer.resolve("/root") == root
    assert reviewer.resolve("/root/reviewer") == reviewer


@pytest.mark.parametrize(
    "path",
    [
        "", "/", "root", "/other", "/root/", "/root//child", "/root/root", "/root/.",
        "/root/..", "/root/Reviewer", "/root/re-view", "/root/子", "/root/child\n",
    ],
)
def test_agent_path_rejects_invalid_segments(path):
    with pytest.raises(ValueError):
        AgentPath.parse(path)


@pytest.mark.parametrize("target", ["", "root", ".", "../reader", "reader/", "a//b"])
def test_agent_path_rejects_invalid_relative_segments(target):
    with pytest.raises(ValueError):
        AgentPath.parse("/root/reviewer").resolve(target)


def test_agent_path_prefix_compares_whole_segments():
    root = AgentPath.parse("/root")
    review = root.resolve("review")

    assert root.is_prefix_of(review)
    assert review.is_prefix_of(review)
    assert review.is_prefix_of(review.resolve("reader"))
    assert not review.is_prefix_of(root.resolve("reviewer"))


def test_logical_turn_and_sampling_identity_are_independent():
    thread_id = uuid4()
    path = AgentPath.parse("/root/reviewer")
    agent = AgentId(team_id=uuid4(), thread_id=thread_id, path=path)
    first_turn = TurnKey(thread_id=thread_id, logical_turn_id=uuid4())
    next_turn = TurnKey(thread_id=thread_id, logical_turn_id=uuid4())
    original = SampleKey(turn=first_turn, generation=1)
    replanned = SampleKey(turn=first_turn, generation=2)

    assert agent.thread_id == first_turn.thread_id == next_turn.thread_id
    assert first_turn != next_turn
    assert original.turn == replanned.turn
    assert original != replanned
    assert AgentId(team_id=uuid4(), thread_id=thread_id, path=path) != agent
    assert {kind.value for kind in MessageKind} == {"dispatch", "message", "followup", "result", "steer", "user_input_reply"}
    assert {reason.value for reason in WaitOutcome} == {"mailbox", "steered", "timed_out"}
