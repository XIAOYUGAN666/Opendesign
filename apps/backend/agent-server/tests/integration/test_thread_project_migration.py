from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from langgraph_sdk import get_sync_client

from tests.integration.test_project_thread_authorization import (
    Phase2ApiServer,
    api_server as phase2_api_server,
    auth_application as phase2_auth_application,
)
from tests.support.agent_server_process import running_agent_server


AGENT_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_NAMESPACE = ("migrations", "thread-project-bindings")


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _status_record(*, cursor: int) -> dict[str, object]:
    timestamp = datetime.now(UTC).isoformat()
    return {
        "schemaVersion": 1,
        "status": "failed",
        "legacyProjectId": None,
        "cursor": cursor,
        "scannedCount": 0,
        "migratedCount": 0,
        "skippedCount": 0,
        "remainingCount": 0,
        "lastErrorCode": "AGENT_SERVER_UNAVAILABLE",
        "startedAt": timestamp,
        "updatedAt": timestamp,
        "completedAt": None,
    }


def _seed_config(application: Path) -> None:
    (application / "phase2-seed.langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": "./deterministic_chat_agent.py:agent"},
                "env": {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_legacy_thread_migration_is_resumable_and_preserves_state(
    phase2_api_server: Phase2ApiServer,
    phase2_auth_application: Path,
) -> None:
    _seed_config(phase2_auth_application)
    with running_agent_server(
        phase2_auth_application,
        project_root=AGENT_ROOT,
        config_name="phase2-seed.langgraph.json",
    ) as seed:
        seed_client = get_sync_client(url=seed.url)
        legacy = seed_client.threads.create(
            graph_id="agent",
            metadata={
                "title": "历史标题",
                "archived": True,
                "legacy_marker": {"preserve": True},
            },
        )
        legacy_id = legacy["thread_id"]
        seed_client.runs.wait(
            legacy_id,
            "agent",
            input={"messages": [{"role": "user", "content": "保留历史"}]},
        )
        legacy_before = seed_client.threads.get(legacy_id)
        state_before = seed_client.threads.get_state(legacy_id)

        second_legacy = seed_client.threads.create(
            graph_id="agent",
            metadata={"title": "第二条历史"},
        )
        bound = seed_client.threads.create(
            graph_id="agent",
            metadata={
                "project_id": phase2_api_server.project_id,
                "workspace_binding_version": phase2_api_server.binding_version,
                "title": "已绑定",
                "archived": False,
            },
        )
        bound_before = seed_client.threads.get(bound["thread_id"])
        seed_client.store.put_item(
            MIGRATION_NAMESPACE,
            "current",
            _status_record(cursor=1),
        )

    with running_agent_server(
        phase2_auth_application,
        project_root=AGENT_ROOT,
        config_name="phase2-auth.langgraph.json",
        extra_env={
            "API_SERVER_URL": phase2_api_server.url,
            "API_SERVER_AGENT_TOKEN": phase2_api_server.agent_token,
        },
    ) as server:
        with httpx.Client(base_url=server.url, timeout=30) as http:
            ui_trigger = http.post(
                "/application/migrations/thread-project-bindings",
                headers=_headers(server.ui_token),
            )
            assert ui_trigger.status_code == 403

            migration_run = http.post(
                "/application/migrations/thread-project-bindings",
                headers=_headers(server.migration_token),
            )
            assert migration_run.status_code == 200, migration_run.text
            status = migration_run.json()
            assert status["status"] == "complete", status["lastErrorCode"]
            assert status["legacyProjectId"] == phase2_api_server.project_id
            assert status["migratedCount"] >= 2

            ui_status = http.get(
                "/application/migrations/thread-project-bindings",
                headers=_headers(server.ui_token),
            )
            assert ui_status.status_code == 200
            assert set(ui_status.json()) == {
                "schemaVersion",
                "status",
                "legacyProjectId",
                "cursor",
                "scannedCount",
                "migratedCount",
                "skippedCount",
                "remainingCount",
                "lastErrorCode",
                "startedAt",
                "updatedAt",
                "completedAt",
            }

            migration_run_again = http.post(
                "/application/migrations/thread-project-bindings",
                headers=_headers(server.migration_token),
            )
            assert migration_run_again.status_code == 200
            assert migration_run_again.json()["status"] == "complete"
            assert migration_run_again.json()["migratedCount"] == status["migratedCount"]

            direct_run = http.post(
                f"/threads/{legacy_id}/runs/wait",
                headers=_headers(server.migration_token),
                json={"assistant_id": "agent", "input": {"messages": []}},
            )
            assert direct_run.status_code == 403

        ui = get_sync_client(url=server.url, headers=_headers(server.ui_token))
        legacy_after = ui.threads.get(legacy_id)
        state_after = ui.threads.get_state(legacy_id)
        bound_after = ui.threads.get(bound["thread_id"])

        assert legacy_after["metadata"] == {
            **legacy_before["metadata"],
            "project_id": phase2_api_server.project_id,
            "workspace_binding_version": phase2_api_server.binding_version,
        }
        assert state_after["values"] == state_before["values"]
        assert bound_after["metadata"] == bound_before["metadata"]
        assert ui.threads.get(second_legacy["thread_id"])["metadata"]["project_id"] == (
            phase2_api_server.project_id
        )
