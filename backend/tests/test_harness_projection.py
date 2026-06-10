from __future__ import annotations

from copy import deepcopy

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.harness.projection import MAX_UI_EVENTS, project_layered_state


def test_project_layered_state_maps_legacy_namespaces():
    legacy_state = {
        "messages": [HumanMessage(content="hello"), AIMessage(content="hi")],
        "agent_todos": [{"id": "todo-1", "status": "open"}],
        "agent_tasks": [{"id": "agent-task-1", "status": "pending"}],
        "background_tasks": [{"id": "task-1", "status": "running"}],
        "team_members": [{"name": "alice", "role": "reviewer"}],
        "team_messages": [{"from_agent": "alice", "content": "ready"}],
        "team_protocols": [{"request_id": "req-1", "status": "pending"}],
        "mcp": {"generic_extension": {"enabled": True}},
        "selected_model": {"model_id": "model-a"},
        "model_trace": [{"model_id": "model-a", "status": "success"}],
        "model_selection": {"mode": "auto"},
        "context_summary": "compressed context",
    }
    events = [{"event_type": "run.started", "sequence": 1}]

    projected = project_layered_state(legacy_state, events=events)

    assert projected["conversation"]["message_count"] == 2
    assert projected["conversation"]["latest_message_type"] == "ai"
    assert projected["planning"]["todos"] == legacy_state["agent_todos"]
    assert projected["planning"]["agent_tasks"] == legacy_state["agent_tasks"]
    assert projected["tasks"]["agent_tasks"] == legacy_state["agent_tasks"]
    assert projected["tasks"]["background_tasks"] == legacy_state["background_tasks"]
    assert projected["tasks"]["team_members"] == legacy_state["team_members"]
    assert projected["tasks"]["team_messages"] == legacy_state["team_messages"]
    assert projected["tasks"]["team_protocols"] == legacy_state["team_protocols"]
    assert projected["extensions"] == legacy_state["mcp"]
    assert projected["model"]["selected"] == legacy_state["selected_model"]
    assert projected["model"]["trace"] == legacy_state["model_trace"]
    assert projected["model"]["selection"] == legacy_state["model_selection"]
    assert projected["context"]["summary"] == "compressed context"
    assert projected["harness"]["kernel_mode"] == "shadow"
    assert projected["ui"]["run_inspector"]["event_count"] == 1


def test_project_layered_state_exposes_harness_state_version_and_event_cursor():
    events = [
        {"event_id": "missing", "event_type": "run.started"},
        {"event_id": "invalid", "event_type": "node.started", "sequence": "bad"},
        {"event_id": "earlier", "event_type": "node.finished", "sequence": 3},
        {"event_id": "latest", "event_type": "node.finished", "sequence": "7"},
    ]

    projected = project_layered_state({}, events=events)

    assert projected["harness"]["state_version"] == "2026-06-10.v1"
    assert projected["harness"]["event_cursor"] == 7
    assert project_layered_state({}, events=[])["harness"]["event_cursor"] == 0


def test_project_layered_state_exposes_events_sorted_by_sequence():
    events = [
        {"event_id": "third", "event_type": "node.finished", "sequence": 3},
        {"event_id": "missing", "event_type": "run.started"},
        {"event_id": "second", "event_type": "node.started", "sequence": "2"},
        {"event_id": "invalid", "event_type": "node.started", "sequence": "bad"},
    ]

    projected = project_layered_state({}, events=events)

    inspector = projected["ui"]["run_inspector"]
    assert [event["event_id"] for event in inspector["events"]] == [
        "missing",
        "invalid",
        "second",
        "third",
    ]
    assert inspector["event_count"] == 4


def test_project_layered_state_bounds_ui_events_to_recent_sequence_window():
    events = [
        {"event_id": f"event-{sequence}", "event_type": "node.finished", "sequence": sequence}
        for sequence in range(MAX_UI_EVENTS + 5)
    ]

    projected = project_layered_state({}, events=reversed(events))

    inspector = projected["ui"]["run_inspector"]
    assert inspector["event_count"] == MAX_UI_EVENTS + 5
    assert [event["sequence"] for event in inspector["events"]] == list(
        range(5, MAX_UI_EVENTS + 5)
    )


@pytest.mark.parametrize(
    ("events", "expected_status"),
    [
        ([], "idle"),
        ([{"event_type": "run.failed", "sequence": 1}], "failed"),
        ([{"event_type": "run.finished", "sequence": 1}], "finished"),
        ([{"event_type": "node.finished", "sequence": 1}], "running"),
        (
            [
                {"event_type": "run.failed", "sequence": 1},
                {"event_type": "node.started", "sequence": 2},
            ],
            "running",
        ),
    ],
)
def test_project_layered_state_derives_latest_status(events, expected_status):
    projected = project_layered_state({}, events=events)

    assert projected["ui"]["run_inspector"]["latest_status"] == expected_status


def test_project_layered_state_extracts_middleware_plan_from_event_output():
    projected = project_layered_state(
        {},
        events=[
            {
                "event_type": "middleware.plan.created",
                "sequence": 1,
                "output_summary": {"middleware_names": ["state", "prompt"]},
            }
        ],
    )

    assert projected["harness"]["middleware_plan"]["middleware_names"] == [
        "state",
        "prompt",
    ]
    assert projected["ui"]["run_inspector"]["middleware_plan"] == [
        "state",
        "prompt",
    ]


def test_project_layered_state_extracts_middleware_plan_from_summary_preview():
    projected = project_layered_state(
        {},
        events=[
            {
                "event_type": "middleware.plan.created",
                "sequence": 1,
                "output_summary": {
                    "type": "dict",
                    "size": 58,
                    "truncated": False,
                    "preview": "{'middleware_names': ['state', 'prompt']}",
                },
            }
        ],
    )

    assert projected["harness"]["middleware_plan"]["middleware_names"] == [
        "state",
        "prompt",
    ]
    assert projected["ui"]["run_inspector"]["middleware_plan"] == [
        "state",
        "prompt",
    ]


def test_project_layered_state_extracts_ui_middleware_plan_from_nested_summary_preview():
    projected = project_layered_state(
        {},
        events=[
            {
                "event_type": "middleware.plan.created",
                "sequence": 1,
                "output_summary": {
                    "middleware_names": {
                        "type": "list",
                        "size": 2,
                        "truncated": False,
                        "preview": "['state', 'prompt']",
                    },
                },
            }
        ],
    )

    assert projected["ui"]["run_inspector"]["middleware_plan"] == [
        "state",
        "prompt",
    ]


def test_project_layered_state_does_not_share_nested_projected_payloads():
    legacy_state = {
        "agent_todos": [
            {
                "id": "todo-1",
                "nested": {"items": [{"status": "open"}]},
            }
        ],
        "mcp": {
            "extension": {
                "settings": {"items": [{"enabled": True}]},
            }
        },
    }
    events = [
        {
            "event_type": "middleware.plan.created",
            "sequence": 1,
            "output_summary": {
                "middleware_names": ["state"],
                "nested": {"items": [{"summary": "original"}]},
            },
        }
    ]

    projected = project_layered_state(legacy_state, events=events)

    projected["planning"]["todos"][0]["nested"]["items"][0]["status"] = "done"
    projected["extensions"]["extension"]["settings"]["items"][0]["enabled"] = False
    projected["ui"]["run_inspector"]["events"][0]["output_summary"]["nested"][
        "items"
    ][0]["summary"] = "changed"

    assert legacy_state["agent_todos"][0]["nested"]["items"][0]["status"] == "open"
    assert legacy_state["mcp"]["extension"]["settings"]["items"][0]["enabled"] is True
    assert events[0]["output_summary"]["nested"]["items"][0]["summary"] == "original"


def test_project_layered_state_does_not_parse_truncated_middleware_plan_preview():
    projected = project_layered_state(
        {},
        events=[
            {
                "event_type": "middleware.plan.created",
                "sequence": 1,
                "output_summary": {
                    "type": "dict",
                    "size": 58,
                    "truncated": True,
                    "preview": "{'middleware_names': ['state', 'prompt']}",
                },
            }
        ],
    )

    assert "middleware_plan" not in projected["harness"]
    assert projected["ui"]["run_inspector"]["middleware_plan"] == []


def test_project_layered_state_does_not_parse_oversized_middleware_plan_preview():
    projected = project_layered_state(
        {},
        events=[
            {
                "event_type": "middleware.plan.created",
                "sequence": 1,
                "output_summary": {
                    "type": "dict",
                    "size": 4096,
                    "truncated": False,
                    "preview": "{'middleware_names': ['state'], 'padding': '"
                    + ("x" * 4096)
                    + "'}",
                },
            }
        ],
    )

    assert "middleware_plan" not in projected["harness"]
    assert projected["ui"]["run_inspector"]["middleware_plan"] == []


def test_project_layered_state_includes_empty_ui_middleware_plan():
    projected = project_layered_state({}, events=[])

    assert projected["ui"]["run_inspector"]["middleware_plan"] == []


def test_project_layered_state_ignores_non_dict_mcp():
    projected = project_layered_state({"mcp": ["not", "a", "dict"]}, events=[])

    assert projected["extensions"] == {}


def test_project_layered_state_does_not_mutate_inputs():
    legacy_state = {
        "messages": [{"type": "human", "content": "hello"}],
        "agent_todos": [{"id": "todo-1"}],
        "mcp": {"extension": {"enabled": True}},
    }
    events = [{"event_type": "run.started", "sequence": 1}]
    original_state = deepcopy(legacy_state)
    original_events = deepcopy(events)

    project_layered_state(legacy_state, events=events)

    assert legacy_state == original_state
    assert events == original_events
