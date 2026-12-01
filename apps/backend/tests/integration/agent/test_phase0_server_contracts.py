from __future__ import annotations

import contextlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import TestAgentServer, running_agent_server


PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
EXPECTED_CONTEXTS = {
    "assistants.read",
    "threads.read",
    "threads.update",
    "threads.create_run",
}
def _headers(server: TestAgentServer, token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


def _store_item_value(item: object) -> dict[str, object]:
    if isinstance(item, dict):
        return item["value"]
    return item.value  # type: ignore[union-attr]


def _write_profile(
    server: TestAgentServer, *, profile: str, expected_revision: int
) -> httpx.Response:
    with httpx.Client(base_url=server.url) as client:
        return client.put(
            "/application/compatibility/permission-profile",
            json={"profile": profile, "expected_revision": expected_revision},
            headers=_headers(server, server.control_token),
        )


def _admission_request(
    server: TestAgentServer,
    method: str,
    path: str,
    *,
    payload: dict[str, object] | None = None,
) -> httpx.Response:
    with httpx.Client(base_url=server.url) as client:
        return client.request(
            method,
            path,
            json=payload,
            headers=_headers(server, server.control_token),
            timeout=10,
        )


def _admission_status(server: TestAgentServer) -> dict[str, object]:
    response = _admission_request(
        server, "GET", "/application/compatibility/admission"
    )
    assert response.status_code == 200
    return response.json()


def _run_contract(server: TestAgentServer, thread_id: str) -> object:
    client = get_sync_client(
        url=server.url, headers=_headers(server, server.internal_token)
    )
    return client.runs.wait(thread_id, "phase0_contract", input={"probe": "run"})


def test_factory_exposes_required_contexts_without_execution_side_effects(
    phase0_server: TestAgentServer,
) -> None:
    client = get_sync_client(
        url=phase0_server.url,
        headers=_headers(phase0_server, phase0_server.internal_token),
    )
    thread = client.threads.create(
        metadata={"workspace_id": "workspace-fixture"},
        graph_id="phase0_contract",
    )
    thread_id = thread["thread_id"]

    assistants = client.assistants.search(graph_id="phase0_contract")
    assistant_id = assistants[0]["assistant_id"]
    client.assistants.get_schemas(assistant_id)
    client.threads.get_state(thread_id)
    client.threads.update_state(thread_id, {"probe": "updated"})
    client.runs.wait(thread_id, "phase0_contract", input={"probe": "run"})

    events = client.store.search_items(("phase0", "factory-events"), limit=100)
    by_context = {
        _store_item_value(item)["access_context"]: _store_item_value(item)
        for item in events["items"]
    }
    assert EXPECTED_CONTEXTS <= set(by_context)
    assert by_context["threads.create_run"]["has_execution_runtime"] is True
    assert all(
        event["has_execution_runtime"] is False
        for context, event in by_context.items()
        if context != "threads.create_run"
    )
    assert all(
        by_context[context]["thread_id"] == thread_id
        for context in ("threads.read", "threads.update", "threads.create_run")
    )
    assert by_context["assistants.read"]["thread_id"] is None


def test_profile_store_metadata_cas_and_default_routes(
    phase0_server: TestAgentServer,
) -> None:
    server = phase0_server
    created = _write_profile(server, profile="auto_review", expected_revision=0)
    assert created.status_code == 200
    assert created.json() == {"profile": "auto_review", "revision": 1}

    with httpx.Client(base_url=server.url) as http:
        fetched = http.get(
            "/application/compatibility/permission-profile",
            headers=_headers(server, server.control_token),
        )
        assert fetched.status_code == 200
        assert fetched.json() == {"profile": "auto_review", "revision": 1}

    client = get_sync_client(
        url=server.url, headers=_headers(server, server.internal_token)
    )
    assert _store_item_value(client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)) == {
        "profile": "auto_review",
        "revision": 1,
    }
    thread = client.threads.create(
        metadata={"workspace_id": "workspace-fixture"}, graph_id="phase0_contract"
    )
    thread_id = thread["thread_id"]
    metadata = client.threads.get(thread_id)["metadata"]
    assert metadata["workspace_id"] == "workspace-fixture"
    assert "path" not in metadata
    run = client.runs.wait(thread_id, "phase0_contract", input={"probe": "run"})
    assert run

    stale = _write_profile(server, profile="full_access", expected_revision=0)
    assert stale.status_code == 409
    assert _store_item_value(client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)) == {
        "profile": "auto_review",
        "revision": 1,
    }

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda _: _write_profile(
                    server, profile="ask_user", expected_revision=1
                ),
                range(2),
            )
        )
    assert sorted(response.status_code for response in responses) == [200, 409]
    assert _store_item_value(client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)) == {
        "profile": "ask_user",
        "revision": 2,
    }

    with httpx.Client(base_url=server.url) as http:
        assert http.get("/ok").status_code == 200
    assert client.threads.get(thread_id)["thread_id"] == thread_id


def test_profile_and_factory_observation_survive_server_restart(
    phase0_application: Path,
) -> None:
    workspace_root = Path(__file__).resolve().parents[3]
    with running_agent_server(
        phase0_application,
        workspace_root=workspace_root,
        config_name="phase0.langgraph.json",
    ) as first:
        assert _write_profile(first, profile="auto_review", expected_revision=0).status_code == 200
        # This disposable dev Store flushes to disk asynchronously.
        store = phase0_application / ".langgraph_api" / "store.pckl"
        deadline = time.monotonic() + 25
        while True:
            with contextlib.suppress(FileNotFoundError):
                if b"auto_review" in store.read_bytes():
                    break
            if time.monotonic() >= deadline:
                pytest.fail("Permission profile did not reach the fixture Store on disk")
            time.sleep(0.1)

    with running_agent_server(
        phase0_application,
        workspace_root=workspace_root,
        config_name="phase0.langgraph.json",
    ) as second:
        with httpx.Client(base_url=second.url) as http:
            response = http.get(
                "/application/compatibility/permission-profile",
                headers=_headers(second, second.control_token),
            )
        assert response.json() == {"profile": "auto_review", "revision": 1}
        client = get_sync_client(
            url=second.url, headers=_headers(second, second.internal_token)
        )
        thread = client.threads.create(
            metadata={"workspace_id": "workspace-fixture"}, graph_id="phase0_contract"
        )
        client.runs.wait(thread["thread_id"], "phase0_contract", input={"probe": "run"})
        events = client.store.search_items(("phase0", "factory-events"), limit=100)
        assert any(
            _store_item_value(item)["profile"] == {
                "profile": "auto_review",
                "revision": 1,
            }
            for item in events["items"]
        )


def test_profile_transition_closes_before_a_preparing_run_can_acquire_again(
    phase0_server: TestAgentServer,
) -> None:
    server = phase0_server
    controls = _admission_request(
        server,
        "PUT",
        "/application/compatibility/admission/controls",
        payload={
            "allow_create_finish": False,
            "allow_cleanup_finish": False,
            "fail_store": True,
        },
    )
    assert controls.status_code == 200

    client = get_sync_client(
        url=server.url, headers=_headers(server, server.internal_token)
    )
    preparing_thread = client.threads.create(graph_id="phase0_contract")
    preparing_thread_id = preparing_thread["thread_id"]

    with ThreadPoolExecutor(max_workers=3) as executor:
        preparing = executor.submit(_run_contract, server, preparing_thread_id)
        transition = None
        late = None
        try:
            started = _admission_request(
                server,
                "POST",
                "/application/compatibility/admission/await-create-started",
            )
            assert started.status_code == 200

            transition = executor.submit(
                _write_profile,
                server,
                profile="auto_review",
                expected_revision=0,
            )
            closed = _admission_request(
                server,
                "POST",
                "/application/compatibility/admission/await-closed",
            )
            assert closed.status_code == 200

            late_thread = client.threads.create(graph_id="phase0_contract")
            late = executor.submit(_run_contract, server, late_thread["thread_id"])

            before_release = _admission_status(server)
            assert before_release["tickets"] == [preparing_thread_id]
            assert before_release["provider_create_count"] == 1
            assert before_release["rejected_count"] == 0

            assert _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_create_finish": True},
            ).status_code == 200
            preparing.result(timeout=5)
            assert _admission_status(server)["tickets"] == []

            assert _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_cleanup_finish": True},
            ).status_code == 200
            completed = transition.result(timeout=5)
            assert completed.status_code == 503
            rejected = _admission_request(
                server,
                "POST",
                "/application/compatibility/admission/await-rejected",
            )
            assert rejected.status_code == 200
            late.result(timeout=5)
        finally:
            _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_create_finish": True, "allow_cleanup_finish": True},
            )
            with contextlib.suppress(Exception):
                preparing.result(timeout=5)
            if transition is not None:
                with contextlib.suppress(Exception):
                    transition.result(timeout=5)
            if late is not None:
                with contextlib.suppress(Exception):
                    late.result(timeout=5)

    reopened = _admission_status(server)
    assert reopened["open"] is False
    assert reopened["revision"] == 0
    assert reopened["provider_create_count"] == 1
    assert reopened["rejected_count"] == 1
    assert reopened["last_rejection"] == "PERMISSION_PROFILE_BUSY"
    with httpx.Client(base_url=server.url) as http:
        profile = http.get(
            "/application/compatibility/permission-profile",
            headers=_headers(server, server.control_token),
        )
    assert profile.json() == {"profile": "ask_user", "revision": 0}


def test_successful_profile_transition_allows_a_new_admission_at_its_revision(
    phase0_server: TestAgentServer,
) -> None:
    server = phase0_server
    assert _admission_request(
        server,
        "PUT",
        "/application/compatibility/admission/controls",
        payload={"allow_create_finish": False, "allow_cleanup_finish": False},
    ).status_code == 200
    client = get_sync_client(
        url=server.url, headers=_headers(server, server.internal_token)
    )
    preparing_thread = client.threads.create(graph_id="phase0_contract")

    with ThreadPoolExecutor(max_workers=2) as executor:
        preparing = executor.submit(_run_contract, server, preparing_thread["thread_id"])
        transition = None
        try:
            assert _admission_request(
                server,
                "POST",
                "/application/compatibility/admission/await-create-started",
            ).status_code == 200
            transition = executor.submit(
                _write_profile,
                server,
                profile="auto_review",
                expected_revision=0,
            )
            assert _admission_request(
                server,
                "POST",
                "/application/compatibility/admission/await-closed",
            ).status_code == 200
            assert _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_create_finish": True},
            ).status_code == 200
            preparing.result(timeout=5)
            assert _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_cleanup_finish": True},
            ).status_code == 200
            completed = transition.result(timeout=5)
            assert completed.status_code == 200
            assert completed.json() == {"profile": "auto_review", "revision": 1}
        finally:
            _admission_request(
                server,
                "PUT",
                "/application/compatibility/admission/controls",
                payload={"allow_create_finish": True, "allow_cleanup_finish": True},
            )
            with contextlib.suppress(Exception):
                preparing.result(timeout=5)
            if transition is not None:
                with contextlib.suppress(Exception):
                    transition.result(timeout=5)

    next_thread = client.threads.create(graph_id="phase0_contract")
    _run_contract(server, next_thread["thread_id"])
    state = client.threads.get_state(next_thread["thread_id"])
    assert state["values"]["observation"]["admission_revision"] == 1


@pytest.mark.parametrize("failure", ["fail_cleanup", "fail_store"])
def test_failed_profile_transition_keeps_admissions_closed_and_profile_visible(
    phase0_server: TestAgentServer,
    failure: str,
) -> None:
    server = phase0_server
    assert _admission_request(
        server,
        "PUT",
        "/application/compatibility/admission/controls",
        payload={failure: True},
    ).status_code == 200

    rejected = _write_profile(server, profile="auto_review", expected_revision=0)
    assert rejected.status_code == 503
    assert _admission_status(server) == {
        "open": False,
        "revision": 0,
        "tickets": [],
        "provider_create_count": 0,
        "rejected_count": 0,
        "last_rejection": None,
    }
    with httpx.Client(base_url=server.url) as http:
        profile = http.get(
            "/application/compatibility/permission-profile",
            headers=_headers(server, server.control_token),
        )
    assert profile.json() == {"profile": "ask_user", "revision": 0}


def test_restart_stays_closed_until_fixture_reconciliation_finishes(
    phase0_application: Path,
) -> None:
    workspace_root = Path(__file__).resolve().parents[3]
    with running_agent_server(
        phase0_application,
        workspace_root=workspace_root,
        config_name="phase0.langgraph.json",
        extra_env={"PHASE0_ADMISSION_START_CLOSED": "1"},
    ) as server:
        assert _admission_status(server)["open"] is False
        reconciled = _admission_request(
            server,
            "POST",
            "/application/compatibility/admission/reconcile",
        )
        assert reconciled.status_code == 200
        assert _admission_status(server)["open"] is True
