from __future__ import annotations

import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    TestAgentServer,
    running_agent_server,
    stage_fixture_application,
)


AGENT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = AGENT_ROOT / "tests" / "fixtures"
FACTORY_EVENTS_NAMESPACE = ("phase3", "factory-events")
RUNTIME_TOKEN = "phase3-runtime-probe-token"


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def _store_item_value(item: object) -> dict[str, object]:
    if isinstance(item, dict):
        value = item["value"]
    else:
        value = item.value  # type: ignore[union-attr]
    assert isinstance(value, dict)
    return value


def _start_probe_server(application: Path):
    return running_agent_server(
        application,
        workspace_root=AGENT_ROOT,
        config_name="phase3_factory_probe.langgraph.json",
        extra_env={"PHASE3_RUNTIME_TOKEN": RUNTIME_TOKEN},
    )


@pytest.fixture
def probe_application(tmp_path: Path) -> Path:
    return stage_fixture_application(
        tmp_path / "application",
        fixture_root=FIXTURE_ROOT,
        fixture_names=(
            "phase3_factory_probe.py",
            "phase3_factory_probe_http_app.py",
        ),
        config_name="phase3_factory_probe.langgraph.json",
    )


def _events(server: TestAgentServer) -> list[dict[str, object]]:
    client = get_sync_client(
        url=server.url,
        headers=_headers(RUNTIME_TOKEN),
    )
    response = client.store.search_items(FACTORY_EVENTS_NAMESPACE, limit=100)
    return [_store_item_value(item) for item in response["items"]]


def _events_for(
    events: list[dict[str, object]], *, access_context: str, thread_id: str | None
) -> list[dict[str, object]]:
    matching = [
        event
        for event in events
        if event["access_context"] == access_context
        and event["thread_id"] == thread_id
    ]
    assert matching
    return matching


def _event_for(
    events: list[dict[str, object]], *, access_context: str, thread_id: str | None
) -> dict[str, object]:
    matching = _events_for(
        events,
        access_context=access_context,
        thread_id=thread_id,
    )
    assert len(matching) == 1
    return matching[0]


def test_factory_keeps_introspection_side_effect_free_and_exposes_public_ids(
    probe_application: Path,
) -> None:
    with _start_probe_server(probe_application) as server:
        client = get_sync_client(url=server.url, headers=_headers(RUNTIME_TOKEN))
        thread_id = str(uuid4())
        client.threads.create(thread_id=thread_id, graph_id="phase3_factory_probe")

        assistant = client.assistants.search(graph_id="phase3_factory_probe")[0]
        assistant_id = assistant["assistant_id"]
        client.assistants.get_schemas(assistant_id)
        client.assistants.get_graph(assistant_id)
        client.threads.get(thread_id)
        client.threads.get_state(thread_id)
        client.threads.update_state(thread_id, {"mode": "normal"})

        created = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": "normal"},
        )
        assert created["thread_id"] == thread_id
        assert isinstance(created["run_id"], str)
        client.runs.join(thread_id, created["run_id"])

        events = _events(server)
        for access_context, event_thread_id in (
            ("assistants.read", None),
            ("threads.read", thread_id),
            ("threads.update", thread_id),
        ):
            for event in _events_for(
                events,
                access_context=access_context,
                thread_id=event_thread_id,
            ):
                assert event["has_execution_runtime"] is False
                assert event["resource_entered"] is False
                assert event["resource_exited"] is False

        execution = _event_for(
            events,
            access_context="threads.create_run",
            thread_id=thread_id,
        )
        assert execution["has_execution_runtime"] is True
        assert execution["resource_entered"] is True
        assert execution["resource_exited"] is True
        assert execution["public_run_id"] == created["run_id"]
        assert execution["store_via_runtime"] is True


@pytest.mark.parametrize("mode", ["normal", "error", "interrupt"])
def test_factory_tears_down_once_after_terminal_error_and_interrupt_runs(
    probe_application: Path, mode: str
) -> None:
    with _start_probe_server(probe_application) as server:
        client = get_sync_client(url=server.url, headers=_headers(RUNTIME_TOKEN))
        thread_id = str(uuid4())
        client.threads.create(thread_id=thread_id, graph_id="phase3_factory_probe")
        created = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": mode},
        )
        client.runs.join(thread_id, created["run_id"])

        execution = _event_for(
            _events(server),
            access_context="threads.create_run",
            thread_id=thread_id,
        )
        assert execution["public_run_id"] == created["run_id"]
        assert execution["resource_enter_count"] == 1
        assert execution["resource_exit_count"] == 1


def test_factory_tears_down_once_after_cancellation(probe_application: Path) -> None:
    with _start_probe_server(probe_application) as server:
        client = get_sync_client(url=server.url, headers=_headers(RUNTIME_TOKEN))
        thread_id = str(uuid4())
        client.threads.create(thread_id=thread_id, graph_id="phase3_factory_probe")
        created = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": "wait"},
        )

        started_deadline = time.monotonic() + 5
        while time.monotonic() < started_deadline:
            candidates = [
                event
                for event in _events(server)
                if event["access_context"] == "threads.create_run"
                and event["thread_id"] == thread_id
            ]
            if candidates and candidates[0]["resource_entered"] is True:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("cancelled factory context did not enter")

        client.runs.cancel(thread_id, created["run_id"], wait=True, action="interrupt")

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            candidates = [
                event
                for event in _events(server)
                if event["access_context"] == "threads.create_run"
                and event["thread_id"] == thread_id
            ]
            if candidates and candidates[0]["resource_exited"] is True:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("cancelled factory context did not tear down")

        execution = _event_for(
            _events(server),
            access_context="threads.create_run",
            thread_id=thread_id,
        )
        assert execution["resource_enter_count"] == 1
        assert execution["resource_exit_count"] == 1


def test_retry_and_resume_keep_the_same_lease_resolution_identity(
    probe_application: Path,
) -> None:
    with _start_probe_server(probe_application) as server:
        client = get_sync_client(url=server.url, headers=_headers(RUNTIME_TOKEN))
        thread_id = str(uuid4())
        client.threads.create(thread_id=thread_id, graph_id="phase3_factory_probe")

        first = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": "normal"},
        )
        client.runs.join(thread_id, first["run_id"])
        retry = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": "normal"},
        )
        client.runs.join(thread_id, retry["run_id"])

        interrupted = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            input={"mode": "interrupt"},
        )
        client.runs.join(thread_id, interrupted["run_id"])
        resumed = client.runs.create(
            thread_id,
            "phase3_factory_probe",
            command={"resume": "continue"},
        )
        client.runs.join(thread_id, resumed["run_id"])

        executions = _events_for(
            _events(server),
            access_context="threads.create_run",
            thread_id=thread_id,
        )
        assert {event["public_run_id"] for event in executions} == {
            first["run_id"],
            retry["run_id"],
            interrupted["run_id"],
            resumed["run_id"],
        }
        assert {event["lease_resolution_identity"] for event in executions} == {
            thread_id
        }


def test_custom_routes_authenticate_before_running_the_handler(
    probe_application: Path,
) -> None:
    with _start_probe_server(probe_application) as server:
        with httpx.Client(base_url=server.url) as http:
            assert http.post("/phase3/probe").status_code == 401
            accepted = http.post(
                "/phase3/probe",
                headers=_headers(RUNTIME_TOKEN),
            )

        assert accepted.status_code == 200
        assert accepted.json() == {"authenticated": True}


def test_probe_uses_only_public_runtime_and_sdk_interfaces() -> None:
    fixture_sources = [
        FIXTURE_ROOT / "phase3_factory_probe.py",
        FIXTURE_ROOT / "phase3_factory_probe_http_app.py",
    ]
    for source in fixture_sources:
        contents = source.read_text(encoding="utf-8")
        assert "langgraph_api" not in contents
        assert "get_store(" not in contents
