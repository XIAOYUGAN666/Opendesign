"""Drive official SDK/HTTP experiments; no product runtime or external software."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from langgraph_sdk import get_client

from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)

AGENT_ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "A",
    "B",
    "C",
    "ordinary-config",
    "pending-resource",
    "reject",
    "maintenance-race",
    "terminal-state",
}


class _Driver:
    def __init__(self, client, http):
        self.client, self.http = client, http

    async def rpc(self, method, path, **body):
        response = await self.http.request(method, path, json=body or None)
        response.raise_for_status()
        return response.json()

    async def state(self):
        return await self.rpc("GET", "/probe/state")

    async def thread(self):
        return (await self.client.threads.create())["thread_id"]

    async def start(self, thread, mode="normal"):
        return await self.client.runs.create(
            thread,
            "agent",
            input={"messages": [{"role": "user", "content": mode}], "mode": mode},
            config={"configurable": {}},
            multitask_strategy="reject",
        )

    async def finish(self, thread, run):
        async with asyncio.timeout(20):
            await self.client.runs.join(thread, run["run_id"])
        await self.rpc("GET", "/probe/finished/" + run["run_id"])
        checkpoint = await self.client.threads.get_state(thread)
        return {
            **checkpoint["values"]["observation"],
            "transport_run_id": run["run_id"],
        }

    async def resume(self, thread):
        checkpoint = await self.client.threads.get_state(thread)
        interrupt_id = checkpoint["tasks"][0]["interrupts"][0]["id"]
        run = await self.client.runs.create(
            thread,
            "agent",
            command={"resume": {interrupt_id: {"decisions": [{"type": "approve"}]}}},
            config={"configurable": {}},
        )
        result = await self.finish(thread, run)
        factory = next(
            event
            for event in (await self.state())["factories"]
            if event["physical_run_id"] == run["run_id"]
        )
        return result, factory

    async def held(self, thread):
        run = await self.start(thread, "wait")
        await self.rpc("GET", "/probe/barrier/" + thread)
        return run

    async def proceed(self, thread, run):
        await self.rpc("POST", "/probe/barrier/" + thread)
        return await self.finish(thread, run)

    async def maintenance(self):
        return (await self.rpc("POST", "/probe/maintenance", action="begin"))["status"]


async def _exercise(d: _Driver, case: str) -> dict[str, object]:
    result = {}
    thread = await d.thread()
    if case == "A":
        a = await d.held(thread)
        await d.rpc("POST", "/probe/configure", ordinary={"units": "m"}, enabled=False)
        result["a"] = await d.proceed(thread, a)
        result["b"] = await d.finish(thread, await d.start(thread))
        observed = await d.state()
        result["admission_factory_checkpoint_match"] = all(
            admission["snapshot"]["ordinary_configuration"]
            == factory["ordinary_configuration"]
            and admission["reference"] == factory["logical_run_id"]
            and any(
                obs["logical_run_id"] == admission["reference"]
                for obs in (result["a"], result["b"])
            )
            for admission, factory in zip(
                observed["admissions"], observed["factories"], strict=True
            )
        )
        before = await d.state()
        await d.client.assistants.get_schemas(a["assistant_id"])
        await d.client.threads.get_state(thread)
        await d.client.threads.update_state(thread, values=None)
        after = await d.state()
        result["inspection_reference_delta"] = (
            after["references"] - before["references"]
        )
        result["inspection_mcp_connection_delta"] = (
            after["mcp_connection_count"] - before["mcp_connection_count"]
        )
        result["same_topology"] = all(
            event["topology"] == after["inspection_topologies"][0]
            for event in after["factories"]
        )
        # Two actual jobs occupy the queue, so the third admission cannot enter factory yet.
        first, second, queued = await d.thread(), await d.thread(), await d.thread()
        first_run, second_run = await d.held(first), await d.held(second)
        queued_run = await d.start(queued)
        result["queued_before_factory"] = not any(
            event["thread_id"] == queued for event in (await d.state())["factories"]
        )
        await d.rpc("POST", "/probe/configure", ordinary={"units": "cm"})
        await d.proceed(first, first_run)
        queued_observation = await d.finish(queued, queued_run)
        result["queued_configuration"] = queued_observation["ordinary_configuration"]
        await d.proceed(second, second_run)
        result["allowed_entries"], result["reserved_field_rejected"] = await _entries(
            d, thread
        )
    elif case == "B":
        a = await d.start(thread, "hitl")
        result["a"] = await d.finish(thread, a)
        result["paused_references"] = (await d.state())["references"]
        await d.rpc("POST", "/probe/configure", ordinary={"units": "m"}, enabled=False)
        result["resumed"], result["resumed_factory"] = await d.resume(thread)
    elif case == "C":
        a = await d.held(thread)
        await d.rpc("POST", "/probe/configure", enabled=False, ordinary={"units": "m"})
        other = await d.thread()
        result["b"] = await d.finish(other, await d.start(other))
        result["old_resource_stopped"] = (await d.state())["old_resource_stopped"]
        result["maintenance_while_active"] = await d.maintenance()
        result["a"] = await d.proceed(thread, a)
    elif case == "ordinary-config":
        await d.rpc(
            "POST",
            "/probe/configure",
            initialize=True,
            ordinary={"units": "mm", "nested": {"precision": [3]}},
        )
        a = await d.start(thread, "hitl")
        result["a"] = await d.finish(thread, a)
        await d.rpc(
            "POST",
            "/probe/configure",
            mutate_nested=True,
            ordinary={"units": "m", "nested": {"precision": [9]}},
        )
        _, factory = await d.resume(thread)
        result["resumed_factory_configuration"] = factory["ordinary_configuration"]
        result["b"] = await d.finish(thread, await d.start(thread))
    elif case == "pending-resource":
        a = await d.held(thread)
        await d.rpc(
            "POST", "/probe/configure", ordinary={"units": "m"}, resource_change=True
        )
        result["old_resource_stopped"] = (await d.state())["old_resource_stopped"]
        other = await d.thread()
        try:
            await d.start(other)
        except httpx.HTTPStatusError as error:
            result["new_resource_request"] = error.response.json()["detail"]
        result["new_request_dispatches"] = len((await d.state())["dispatches"])
        await d.proceed(thread, a)
        final = await d.state()
        result.update(
            pending_apply=final["pending_apply"],
            effective_resource_revision=final["effective_resource_revision"],
        )
    elif case == "reject":
        a = await d.held(thread)
        result["references_before_reject"] = (await d.state())["references"]
        try:
            await d.start(thread)
        except httpx.HTTPStatusError as error:
            result["rejection_status"] = error.response.status_code
        cleanup = await d.rpc("POST", "/probe/reconcile", thread=thread)
        result["candidate_reference_released"] = len(cleanup["released"]) == 1
        result["references_after_reject"] = (await d.state())["references"]
        response = await d.http.post(
            f"/threads/{thread}/runs",
            json={
                "assistant_id": "agent",
                "config": {"configurable": {"probe_scope_ref": "forged"}},
            },
        )
        result["reserved_field_status"] = response.status_code
        await d.proceed(thread, a)
    elif case == "maintenance-race":
        await d.maintenance()
        try:
            await d.start(thread)
        except httpx.HTTPStatusError as error:
            result["maintenance_first_admission_status"] = error.response.status_code
        await d.rpc("POST", "/probe/maintenance", action="finish")
        a = await d.held(thread)
        result["admission_first_maintenance"] = await d.maintenance()
        await d.proceed(thread, a)
    elif case == "terminal-state":
        for mode in ("normal", "error", "wait", "hitl"):
            other = await d.thread()
            run = await d.held(other) if mode == "wait" else await d.start(other, mode)
            if mode == "wait":
                await d.client.runs.cancel(
                    other, run["run_id"], wait=True, action="interrupt"
                )
            if mode == "error":
                await d.client.runs.join(other, run["run_id"])
                await d.rpc("GET", "/probe/finished/" + run["run_id"])
            else:
                await d.finish(other, run)
            observed = await d.state()
            result[{"normal": "success", "wait": "cancel"}.get(mode, mode)] = {
                "references": observed["references"],
                "factory_exited": observed["factories"][-1]["factory_exited"],
            }
    final = await d.state()
    result["dispatch_count"] = len(final["dispatches"])
    result["final_references"] = final["references"]
    result["observations"] = final
    result["case"] = case
    return result


async def _entries(d, thread):
    accepted, rejected = set(), []
    for entry in ("runs", "runs/stream", "runs/wait", "commands"):
        payload = {
            "assistant_id": "agent",
            "input": {
                "messages": [{"role": "user", "content": "normal"}],
                "mode": "normal",
            },
            "config": {"configurable": {}},
        }
        body = (
            {"id": 1, "method": "run.start", "params": payload}
            if entry == "commands"
            else payload
        )
        response = await d.http.post(f"/threads/{thread}/{entry}", json=body)
        response.raise_for_status()
        if entry == "commands":
            assert response.json()["type"] != "error", response.text
        run = (await d.client.runs.list(thread))[0]
        await d.finish(thread, run)
        assert (
            run["metadata"]["probe_scope_ref"]
            == (await d.client.threads.get_state(thread))["values"]["observation"][
                "logical_run_id"
            ]
        )
        accepted.add(entry)
        payload["config"]["configurable"]["probe_scope_ref"] = "forged"
        response = await d.http.post(f"/threads/{thread}/{entry}", json=body)
        rejected.append(
            response.status_code == 422
            or (entry == "commands" and response.json().get("type") == "error")
        )
    return accepted, rejected


async def run_snapshot_probe(case: str) -> dict[str, object]:
    if case not in CASES:
        raise ValueError("Unknown P01 case")
    with TemporaryDirectory(prefix="plugin-snapshot-probe-") as directory:
        application = stage_fixture_application(
            Path(directory),
            fixture_root=AGENT_ROOT / "tests/fixtures",
            fixture_names=("unified_plugin_probe.py",),
            config_name="langgraph.json",
        )
        (application / "langgraph.json").write_text(
            json.dumps(
                {
                    "dependencies": ["."],
                    "graphs": {"agent": "unified_plugin_probe:make_graph"},
                    "env": {},
                    "auth": {
                        "path": "unified_plugin_probe:auth",
                        "disable_studio_auth": True,
                    },
                    "http": {
                        "app": "unified_plugin_probe:app",
                        "middleware_order": "auth_first",
                        "enable_custom_route_auth": True,
                    },
                }
            ),
            encoding="utf-8",
        )
        with running_agent_server(
            application, workspace_root=AGENT_ROOT, jobs_per_worker=2
        ) as server:
            headers = {"authorization": "Bearer " + server.ui_token}
            async with (
                get_client(url=server.url, headers=headers) as client,
                httpx.AsyncClient(
                    base_url=server.url, headers=headers, timeout=20
                ) as http,
            ):
                try:
                    return await _exercise(_Driver(client, http), case)
                except Exception as error:
                    error.add_note(
                        server.output_path.read_text(
                            encoding="utf-8", errors="replace"
                        )[-10000:]
                    )
                    raise


async def run_approval_probe(case: str) -> dict[str, object]:
    """Run root-agent P02 against an isolated real local HTTP Server."""
    if case not in {
        "approve",
        "reject",
        "stop-running",
        "abandon-pending",
        "parallel",
        "stop-respond-race",
        "partial-end",
        "auth-write",
        "workspace-draft",
    }:
        raise ValueError("Unknown P02 case")
    with TemporaryDirectory(prefix="plugin-approval-probe-") as directory:
        application = stage_fixture_application(
            Path(directory),
            fixture_root=AGENT_ROOT / "tests/fixtures",
            fixture_names=("unified_plugin_probe.py",),
            config_name="langgraph.json",
        )
        (application / "langgraph.json").write_text(
            json.dumps(
                {
                    "dependencies": ["."],
                    "graphs": {"agent": "unified_plugin_probe:p02_make_graph"},
                    "env": {},
                    "auth": {
                        "path": "unified_plugin_probe:p02_auth",
                        "disable_studio_auth": True,
                    },
                    "http": {
                        "app": "unified_plugin_probe:p02_app",
                        "middleware_order": "auth_first",
                        "enable_custom_route_auth": True,
                    },
                }
            ),
            encoding="utf-8",
        )
        with running_agent_server(
            application,
            workspace_root=AGENT_ROOT,
            extra_env={
                "AGENT_SERVER_STATE_DIR": str(application / "private-state"),
                "PYTHONPATH": str(AGENT_ROOT),
                "P02_AGENT_ROOT": str(AGENT_ROOT),
                "E2B_API_KEY": "",
                "LANGSMITH_TRACING": "false",
            },
        ) as server:
            headers = {"authorization": "Bearer " + server.ui_token}
            async with (
                get_client(url=server.url, headers=headers) as client,
                httpx.AsyncClient(
                    base_url=server.url, headers=headers, timeout=30
                ) as http,
            ):
                try:
                    observed = await _approval_exercise(client, http, server, case)
                    if report_dir := os.environ.get("P02_REPORT_DIR"):
                        Path(report_dir, f"task-2-observation-{case}.json").write_text(
                            json.dumps(observed, indent=2), encoding="utf-8"
                        )
                    return observed
                except Exception as error:
                    error.add_note(
                        server.output_path.read_text(
                            encoding="utf-8", errors="replace"
                        )[-8000:]
                    )
                    raise


def _interrupt_ids(state):
    return [
        interrupt["id"]
        for task in state["tasks"]
        for interrupt in task.get("interrupts", [])
    ]


async def _approval_exercise(client, http, server, case):
    thread = (await client.threads.create())["thread_id"]
    run = await client.runs.create(
        thread,
        "agent",
        input={
            "messages": [
                {
                    "role": "user",
                    "content": "workspace-draft"
                    if case == "workspace-draft"
                    else "probe",
                }
            ]
        },
    )
    await client.runs.join(thread, run["run_id"])
    current = await client.threads.get_state(thread)
    assert _interrupt_ids(current), current
    before = (await http.get("/probe/state")).json()
    result = {
        "paused_run_status": (await client.runs.get(thread, run["run_id"]))["status"],
        "interrupt_ids_before": _interrupt_ids(current),
        "model_calls_before": before["model_calls"],
        "checkpoint_before": current["checkpoint"],
        "tool_call_ids": [
            call["id"]
            for message in current["values"]["messages"]
            for call in message.get("tool_calls", [])
            if call["id"].startswith("pending-")
        ],
    }
    if case == "abandon-pending":
        protected_thread = (await client.threads.create())["thread_id"]
        protected_run = await client.runs.create(
            protected_thread,
            "agent",
            input={"messages": [{"role": "user", "content": "probe"}]},
        )
        await client.runs.join(protected_thread, protected_run["run_id"])
        protected_state = await client.threads.get_state(protected_thread)
        assert protected_state["values"]["thread_approval_grants"]
    if case == "stop-running":
        response = await http.post(
            f"/threads/{thread}/runs/{run['run_id']}/cancel",
            params={"wait": "true", "action": "interrupt"},
        )
        result["cancel_status"] = response.status_code
        result["cancel_error"] = response.json()
    elif case in {"approve", "reject"}:
        resume = {
            interrupt["id"]: {
                "decisions": [
                    {"type": case} for _ in interrupt["value"]["action_requests"]
                ]
            }
            for task in current["tasks"]
            for interrupt in task["interrupts"]
        }
        response = await http.post(
            f"/threads/{thread}/runs",
            json={
                "assistant_id": "agent",
                "command": {"resume": resume},
                "durability": "sync",
            },
        )
        response.raise_for_status()
        resumed = response.json()
        await client.runs.join(thread, resumed["run_id"])
    else:
        if case == "auth-write":
            payload = {"values": {"messages": []}, "as_node": "model"}
            response = await http.post(
                f"/threads/{thread}/state",
                json=payload,
                headers={"authorization": "Bearer " + server.internal_token},
            )
            result["unrestricted_runtime_update_status"] = response.status_code
            result["guarded_ui_update_status"] = (
                await http.post(f"/threads/{thread}/state", json=payload)
            ).status_code
            result["guarded_ui_bulk_initialization_status"] = (
                await http.post(
                    "/threads",
                    json={
                        "graph_id": "agent",
                        "supersteps": [
                            {
                                "updates": [
                                    {
                                        "values": {"messages": []},
                                        "as_node": current["tasks"][0]["name"],
                                    }
                                ]
                            }
                        ],
                    },
                )
            ).status_code
            result["forged_internal_update_status"] = (
                await http.post(
                    f"/threads/{thread}/state",
                    json=payload,
                    headers={
                        "authorization": "Bearer " + server.internal_token,
                        "x-probe-internal-intent": "forged",
                    },
                )
            ).status_code
            result.update((await http.get(f"/probe/production-auth/{thread}")).json())
        if case == "stop-respond-race":
            # One official interrupt covers both tool calls. A partial decision
            # group must be rejected by the current real coordinator.
            response = await http.post(
                f"/threads/{thread}/runs",
                json={
                    "assistant_id": "agent",
                    "command": {
                        "resume": {
                            result["interrupt_ids_before"][0]: {
                                "decisions": [{"type": "approve"}]
                            }
                        }
                    },
                },
            )
            result["partial_respond_status"] = response.status_code
            end_task = asyncio.create_task(
                http.post(f"/probe/end/{thread}", json={"hold": True})
            )
            await http.get(f"/probe/between/{thread}")
            result["respond_while_ending_status"] = (
                await http.post(
                    f"/threads/{thread}/runs",
                    json={
                        "assistant_id": "agent",
                        "command": {
                            "resume": {
                                result["interrupt_ids_before"][0]: {
                                    "decisions": [
                                        {"type": "approve"},
                                        {"type": "approve"},
                                    ]
                                }
                            }
                        },
                    },
                )
            ).status_code
            await http.post(f"/probe/between/{thread}")
            response = await end_task
        else:
            response = await http.post(
                f"/probe/end/{thread}", json={"fail_second": case == "partial-end"}
            )
        if case == "workspace-draft":
            assert response.status_code == 409, response.text
            result.update(response.json())
        elif case == "partial-end":
            assert response.status_code == 503, response.text
            state = (await http.get("/probe/state")).json()
            result["scope_phase"] = state["scopes"][thread]["phase"]
            attempt = await http.post(
                f"/threads/{thread}/runs",
                json={
                    "assistant_id": "agent",
                    "input": {
                        "messages": [{"role": "user", "content": "must be blocked"}]
                    },
                },
            )
            result["new_message_accepted"] = attempt.status_code < 400
            retry = await http.post(f"/probe/end/{thread}", json={})
            retry.raise_for_status()
            result["retry_next"] = (await client.threads.get_state(thread))["next"]
        else:
            response.raise_for_status()
            result.update(response.json())
            final_checkpoint = (await client.threads.get_state(thread))["checkpoint"]
            repeated = await http.post(f"/probe/end/{thread}", json={})
            repeated.raise_for_status()
            result["repeat_end_checkpoint_unchanged"] = (
                repeated.json()["checkpoint"] == final_checkpoint
            )
            if case == "stop-respond-race":
                other = (await client.threads.create())["thread_id"]
                first = await client.runs.create(
                    other,
                    "agent",
                    input={"messages": [{"role": "user", "content": "respond-first"}]},
                )
                await client.runs.join(other, first["run_id"])
                pending = await client.threads.get_state(other)
                resume = {
                    interrupt["id"]: {
                        "decisions": [
                            {"type": "approve"}
                            for _ in interrupt["value"]["action_requests"]
                        ]
                    }
                    for task in pending["tasks"]
                    for interrupt in task["interrupts"]
                }
                accepted = await http.post(
                    f"/threads/{other}/runs",
                    json={
                        "assistant_id": "agent",
                        "command": {"resume": resume},
                        "durability": "sync",
                    },
                )
                accepted.raise_for_status()
                await http.get(f"/probe/execution/{other}")
                result["end_after_respond_claim_status"] = (
                    await http.post(f"/probe/end/{other}", json={})
                ).status_code
                await http.post(f"/probe/execution/{other}")
                await client.runs.join(other, accepted.json()["run_id"])
                result["respond_winner_dispatch_count"] = sum(
                    item["thread"] == other
                    for item in (await http.get("/probe/state")).json()["dispatches"]
                )
    final = await client.threads.get_state(thread)
    observation = (await http.get("/probe/state")).json()
    all_calls = {
        call["id"]
        for message in final["values"]["messages"]
        for call in message.get("tool_calls", [])
    }
    paired = {
        message["tool_call_id"]
        for message in final["values"]["messages"]
        if message["type"] == "tool"
    }
    result.update(
        next=final["next"],
        tasks=final["tasks"],
        interrupt_ids_after=_interrupt_ids(final),
        dispatch_count=sum(
            item["thread"] == thread for item in observation["dispatches"]
        ),
        model_calls_after=observation["model_calls"],
        unpaired_tool_call_ids=sorted(all_calls - paired),
        execution_claims_deleted=len(
            set(observation["scopes"][thread].get("claims_before", {}))
            - set(observation["scopes"][thread].get("claims_after", {}))
        ),
        workspace_draft_retained=bool(final["values"].get("workspace_draft")),
        observation=observation,
    )
    result.setdefault("scope_phase", observation["scopes"][thread]["phase"])
    scope = observation["scopes"][thread]
    result.update(
        retained_claim_count=len(scope.get("claims_after", {})),
        unrelated_grant_count=len(scope.get("grants_before", [])),
        completed_claim_replay_blocked=scope.get("replay_blocked", False),
    )
    if case == "abandon-pending":
        result["other_thread_state_unchanged"] = (
            await client.threads.get_state(protected_thread)
        ) == protected_state
        subsequent = await client.runs.create(
            thread,
            "agent",
            input={"messages": [{"role": "user", "content": "after-ended-answer"}]},
        )
        await client.runs.join(thread, subsequent["run_id"])
        subsequent_state = await client.threads.get_state(thread)
        result["next_message_new_logical_run"] = (
            subsequent_state["values"]["effective_run_context"]["logicalRunId"]
            != final["values"]["effective_run_context"]["logicalRunId"]
        )
        result["next_message_run_status"] = (
            await client.runs.get(thread, subsequent["run_id"])
        )["status"]
    if case == "approve":
        subsequent = await client.runs.create(
            thread,
            "agent",
            input={"messages": [{"role": "user", "content": "next approval task"}]},
        )
        await client.runs.join(thread, subsequent["run_id"])
        response = await http.post(f"/probe/end/{thread}", json={})
        result["next_task_end_status"] = response.status_code
        response.raise_for_status()
        ended_state = await client.threads.get_state(thread)
        messages = ended_state["values"]["messages"]
        anchor = max(
            index for index, message in enumerate(messages) if message.get("tool_calls")
        )
        latest_calls = messages[anchor]["tool_calls"]
        latest_ids = {call["id"] for call in latest_calls}
        result["next_task_tool_call_ids_reused"] = bool(
            latest_ids.intersection(result["tool_call_ids"])
        )
        result["next_task_cancel_receipt_count"] = sum(
            message.get("tool_call_id") in latest_ids
            and message.get("status") == "error"
            for message in messages[anchor + 1 :]
        )
        result["next_task_unpaired_tool_call_ids"] = sorted(
            latest_ids
            - {
                message["tool_call_id"]
                for message in messages[anchor + 1 :]
                if message["type"] == "tool"
            }
        )
        result["next_task_total_dispatch_count"] = sum(
            item["thread"] == thread
            for item in (await http.get("/probe/state")).json()["dispatches"]
        )
    return result
