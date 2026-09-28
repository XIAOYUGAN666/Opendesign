from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from threading import Barrier

import httpx
import pytest
from langgraph_sdk import get_sync_client

from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload
from tests.support.workspace_runtime_stack import running_workspace_runtime_stack


@pytest.mark.parametrize("prompt", ["repeat exact", "mixed batch"])
def test_exact_subsequent_grant_and_ordered_mixed_batch(
    tmp_path: Path, prompt: str
) -> None:
    with running_workspace_runtime_stack(tmp_path, approval=True) as stack:
        workspace = stack.create_workspace()
        thread = str(stack.create_bound_thread(workspace))
        headers = {"Authorization": f"Bearer {stack.agent.ui_token}"}
        client = get_sync_client(url=stack.agent.url, headers=headers)
        first = client.runs.wait(
            thread,
            "agent",
            input={"messages": [{"role": "user", "content": prompt}]},
            durability="sync",
        )
        assert "__error__" not in first
        pending = client.threads.get_state(thread)
        interrupt = next(
            item for task in pending["tasks"] for item in task.get("interrupts", [])
        )
        decisions = (
            [{"type": "approve"}]
            if prompt == "repeat exact"
            else [{"type": "reject"}, {"type": "approve"}]
        )
        response = {"decisions": decisions}
        if prompt == "repeat exact":
            response["grant_requests"] = ["phase6-repeat-0"]
        body = {
            "assistant_id": "agent",
            "command": {"resume": {interrupt["id"]: response}},
            "durability": "sync",
        }
        protocol_body = {
            "id": 1,
            "method": "input.respond",
            "params": {
                "namespace": [],
                "interrupt_id": interrupt["id"],
                "response": response,
            },
        }
        with httpx.Client(
            base_url=stack.agent.url, headers=headers, timeout=30
        ) as http:
            if prompt == "mixed batch":
                for invalid in [
                    decisions[:1],
                    decisions + [{"type": "approve"}],
                    [{"type": "edit"}, decisions[1]],
                ]:
                    malformed = deepcopy(body)
                    malformed["command"]["resume"][interrupt["id"]]["decisions"] = (
                        invalid
                    )
                    assert (
                        http.post(
                            f"/threads/{thread}/runs/wait", json=malformed
                        ).status_code
                        == 422
                    )
                    assert not (workspace.workspace_root / "approval.txt").exists()
                    assert not (workspace.workspace_root / "denied.txt").exists()
            prior_run_ids = {run["run_id"] for run in client.runs.list(thread)}
            result = http.post(f"/threads/{thread}/commands", json=protocol_body)
            assert result.status_code == 200, result.text
            assert result.json() == {
                "type": "success",
                "id": 1,
                "result": {},
                "meta": {},
            }
            resumed = next(
                run
                for run in client.runs.list(thread)
                if run["run_id"] not in prior_run_ids
            )
            joined = client.runs.join(thread, resumed["run_id"])
            assert "__error__" not in joined
        final = client.threads.get_state(thread)
        assert not [
            item for task in final["tasks"] for item in task.get("interrupts", [])
        ]
        assert (
            final["values"]["effective_run_context"]
            == pending["values"]["effective_run_context"]
        )
        grants = final["values"].get("thread_approval_grants", [])
        assert len(grants) == (1 if prompt == "repeat exact" else 0)
        if grants:
            assert grants[0]["sourceInterruptId"] == interrupt["id"]
        assert (
            workspace.workspace_root / "approval.txt"
        ).read_bytes() == b"approved\n" * (2 if prompt == "repeat exact" else 1)
        assert not (workspace.workspace_root / "denied.txt").exists()
        assert len(list((stack.test_root / "sandbox-provider").glob("*.json"))) == 1
        assert stack.readiness(workspace)["ready"] is True


@pytest.mark.parametrize("option", ["deny", "once", "thread"])
@pytest.mark.parametrize("restart", [False, True])
def test_production_approval_reconnects_exact_session_and_applies_once(
    tmp_path: Path, option: str, restart: bool
) -> None:
    with (
        running_workspace_runtime_stack(tmp_path, approval=True) as stack,
        ExitStack() as contexts,
    ):
        workspace = stack.create_workspace()
        thread_id = str(stack.create_bound_thread(workspace))
        headers = {"Authorization": f"Bearer {stack.agent.ui_token}"}
        client = get_sync_client(url=stack.agent.url, headers=headers)
        started = client.runs.wait(
            thread_id,
            "agent",
            input={"messages": [{"role": "user", "content": "write fixture"}]},
            durability="sync",
        )
        if "__error__" in started:
            diagnostics = stack.agent.output_path.read_text(
                encoding="utf-8", errors="replace"
            )
            errors = [
                line
                for line in diagnostics.splitlines()
                if line.startswith(
                    (
                        "AttributeError:",
                        "TypeError:",
                        "ValueError:",
                        "RuntimeError:",
                        "BlockingError:",
                        "PermissionError:",
                    )
                )
            ]
            pytest.fail(str(started["__error__"]) + " underlying=" + repr(errors[-4:]))
        pending = client.threads.get_state(thread_id)
        interrupts = [
            item for task in pending["tasks"] for item in task.get("interrupts", [])
        ]
        assert len(interrupts) == 1
        interrupt = interrupts[0]
        payload = ApprovalInterruptPayload.model_validate(interrupt["value"])
        frozen = pending["values"]["effective_run_context"]
        assert not (workspace.workspace_root / "approval.txt").exists()
        if restart:
            contexts.enter_context(stack.restarted_agent())
            headers = {"Authorization": f"Bearer {stack.agent.ui_token}"}
            client = get_sync_client(url=stack.agent.url, headers=headers)
            hydrated = client.threads.get_state(thread_id)
            assert [
                item
                for task in hydrated["tasks"]
                for item in task.get("interrupts", [])
            ] == interrupts
            assert hydrated["values"]["effective_run_context"] == frozen
        body = {
            "assistant_id": "agent",
            "command": {
                "resume": {
                    interrupt["id"]: {
                        "decisions": [
                            {"type": "reject" if option == "deny" else "approve"}
                            for action in payload.actions
                        ],
                        "grant_requests": [
                            action.tool_call_id for action in payload.actions
                        ]
                        if option == "thread"
                        else [],
                    },
                }
            },
            "durability": "sync",
        }
        with httpx.Client(
            base_url=stack.agent.url, headers=headers, timeout=30
        ) as http:
            assert (
                http.post(
                    f"/threads/{thread_id}/runs/wait",
                    json={"assistant_id": "agent", "input": {"messages": []}},
                ).status_code
                == 409
            )
            result = http.post(f"/threads/{thread_id}/runs/wait", json=body)
            assert result.status_code == 200, result.text
            finished = client.threads.get_state(thread_id)
            assert not [
                item
                for task in finished["tasks"]
                for item in task.get("interrupts", [])
            ]
            assert finished["values"]["effective_run_context"] == frozen
            assert (
                http.post(f"/threads/{thread_id}/runs/wait", json=body).status_code
                == 409
            )
        if option == "deny":
            assert not (workspace.workspace_root / "approval.txt").exists()
            assert any(
                message.get("content") == "PERMISSION_ACTION_DENIED"
                for message in finished["values"]["messages"]
            )
        else:
            assert (
                workspace.workspace_root / "approval.txt"
            ).read_bytes() == b"approved\n"
        grants = finished["values"].get("thread_approval_grants", [])
        assert len(grants) == (1 if option == "thread" else 0)
        if grants:
            assert grants[0]["sourceInterruptId"] == interrupt["id"]
        assert stack.readiness(workspace)["ready"] is True
        assert len(list((stack.test_root / "sandbox-provider").glob("*.json"))) == 1


def test_twenty_real_http_duplicate_resume_races(tmp_path: Path) -> None:
    with running_workspace_runtime_stack(tmp_path, approval=True) as stack:
        headers = {"Authorization": f"Bearer {stack.agent.ui_token}"}
        client = get_sync_client(url=stack.agent.url, headers=headers)

        def submit(thread, body, barrier):
            barrier.wait(timeout=10)
            return httpx.post(
                f"{stack.agent.url}/threads/{thread}/runs/wait",
                headers=headers,
                json=body,
                timeout=30,
            ).status_code

        for _ in range(20):
            workspace = stack.create_workspace()
            thread = str(stack.create_bound_thread(workspace))
            first = client.runs.wait(
                thread,
                "agent",
                input={"messages": [{"role": "user", "content": "bounded race"}]},
                durability="sync",
            )
            assert "__error__" not in first
            pending = client.threads.get_state(thread)
            interrupt = next(
                item for task in pending["tasks"] for item in task.get("interrupts", [])
            )
            body = {
                "assistant_id": "agent",
                "command": {
                    "resume": {
                        interrupt["id"]: {
                            "decisions": [
                                {"type": "approve"},
                            ],
                        },
                    }
                },
                "durability": "sync",
            }
            barrier = Barrier(2)

            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [
                    executor.submit(submit, thread, body, barrier) for _ in range(2)
                ]
                assert sorted(item.result() for item in futures) == [200, 409]
            assert (
                workspace.workspace_root / "approval.txt"
            ).read_bytes() == b"approved\n"
            assert (
                client.threads.get_state(thread)["values"]["effective_run_context"]
                == pending["values"]["effective_run_context"]
            )
        assert len(list((stack.test_root / "sandbox-provider").glob("*.json"))) == 20
