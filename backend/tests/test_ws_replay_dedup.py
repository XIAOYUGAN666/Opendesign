from app.api.agent import _merge_replay_events


def test_merge_replay_events_deduplicates_by_seq_and_orders() -> None:
    in_memory = [
        {"type": "progress", "seq": 2, "message": "m2"},
        {"type": "result", "seq": 3, "output": "done"},
    ]
    persisted = [
        {"type": "progress", "seq": 1, "message": "m1"},
        {"type": "progress", "seq": 2, "message": "m2-from-db"},
        {"type": "result", "seq": 3, "output": "done-from-db"},
    ]

    merged = _merge_replay_events(
        in_memory_events=in_memory,
        persisted_events=persisted,
        last_event_seq=0,
    )

    assert [item["seq"] for item in merged] == [1, 2, 3]
    # Keep first-seen event payload for duplicated seq entries.
    assert merged[1]["message"] == "m2"
    assert merged[2]["output"] == "done"


def test_merge_replay_events_respects_last_event_seq_and_passthrough() -> None:
    in_memory = [
        {"type": "progress", "seq": 4, "message": "m4"},
        {"type": "resume_ack", "from_seq": 3, "to_seq": 4},
    ]
    persisted = [
        {"type": "progress", "seq": 3, "message": "old"},
        {"type": "result", "seq": 5, "output": "ok"},
    ]

    merged = _merge_replay_events(
        in_memory_events=in_memory,
        persisted_events=persisted,
        last_event_seq=3,
    )

    assert [item["seq"] for item in merged if "seq" in item] == [4, 5]
    assert any(item.get("type") == "resume_ack" for item in merged)
