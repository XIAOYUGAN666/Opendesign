from __future__ import annotations

import asyncio
import json
import logging
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from src.agent.approvals.state_client import (
    ApprovalStateClient,
    ApprovalStateError,
    PendingApprovalInterrupt,
    PendingApprovalSnapshot,
    _read_state_response,
    _state_request_timeout,
)
from src.agent.approvals.interrupts import (
    ApprovalActionRequest,
    ApprovalDisplay,
    ApprovalInterruptPayload,
    ApprovalInterruptResponse,
)
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.runtime.context import AgentRuntimeContext
from src.agent.workspace.environment import PermissionProfileControlEnvironment
from src.interfaces.langgraph.approval_resume import (
    ApprovalResumeCoordinator,
    ApprovalResumeError,
    ApprovalResumeMiddleware,
)
from src.agent.workspace.workspace_draft import DraftReference


def test_official_state_read_allows_cold_graph_load_but_stays_bounded() -> None:
    timeout = _state_request_timeout()
    assert 3.0 <= timeout.read <= 8.0
    assert timeout.connect == 2.0


@pytest.mark.asyncio
async def test_state_self_read_retries_one_fresh_official_read_after_read_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("cold state route", request=request)
        return httpx.Response(200, json={"values": {}, "tasks": []})

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        "src.agent.approvals.state_client.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    client = ApprovalStateClient(
        PermissionProfileControlEnvironment(
            agent_server_url="http://127.0.0.1:2024",
            agent_server_runtime_token=SecretStr("runtime-token"),
        )
    )
    assert await client.read_pending(uuid4()) is None
    assert calls == 2


@pytest.mark.asyncio
async def test_state_self_read_retries_one_fresh_official_read_after_connect_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectTimeout("private connection", request=request)
        return httpx.Response(200, json={"values": {}, "tasks": []})

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        "src.agent.approvals.state_client.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    client = ApprovalStateClient(
        PermissionProfileControlEnvironment(
            agent_server_url="http://127.0.0.1:2024",
            agent_server_runtime_token=SecretStr("runtime-token"),
        )
    )
    assert await client.read_pending(uuid4()) is None
    assert calls == 2


@pytest.mark.asyncio
async def test_state_self_read_does_not_retry_non_timeout_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("private connection", request=request)

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        "src.agent.approvals.state_client.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    client = ApprovalStateClient(
        PermissionProfileControlEnvironment(
            agent_server_url="http://127.0.0.1:2024",
            agent_server_runtime_token=SecretStr("runtime-token"),
        )
    )
    with pytest.raises(ApprovalStateError, match="APPROVAL_STATE_UNAVAILABLE"):
        await client.read_pending(uuid4())
    assert calls == 1


@pytest.mark.asyncio
async def test_state_self_read_fails_closed_after_two_read_timeouts(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("private request", request=request)

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        "src.agent.approvals.state_client.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    client = ApprovalStateClient(
        PermissionProfileControlEnvironment(
            agent_server_url="http://127.0.0.1:2024",
            agent_server_runtime_token=SecretStr("runtime-token"),
        )
    )
    with (
        caplog.at_level(logging.WARNING),
        pytest.raises(ApprovalStateError, match="APPROVAL_STATE_UNAVAILABLE"),
    ):
        await client.read_pending(uuid4())
    assert calls == 2
    assert "private request" not in caplog.text


@pytest.mark.asyncio
async def test_state_budget_is_separate_from_the_small_approval_response_budget() -> (
    None
):
    # GET state includes the conversation, not merely the approval envelope.
    value = {"values": {"messages": [{"content": "x" * 100_000}]}, "tasks": []}
    assert await _read_state_response(httpx.Response(200, json=value)) == value
    with pytest.raises(ApprovalStateError, match="APPROVAL_STATE_UNAVAILABLE"):
        await _read_state_response(
            httpx.Response(
                200, headers={"content-length": str(8 * 1024 * 1024 + 1)}, content=b"{}"
            )
        )


@pytest.mark.asyncio
async def test_state_read_failure_logs_only_safe_http_status(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with (
        caplog.at_level(logging.WARNING),
        pytest.raises(ApprovalStateError, match="APPROVAL_STATE_UNAVAILABLE"),
    ):
        await _read_state_response(httpx.Response(503, content=b"secret-response"))
    assert "approval state read failed stage=http status=503" in caplog.text
    assert "secret-response" not in caplog.text


def effective(thread_id: UUID) -> EffectiveRunContext:
    return EffectiveRunContext(
        web_access_enabled=False,
        thread_id=thread_id,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )


def payload() -> ApprovalInterruptPayload:
    action = ApprovalActionRequest(
        tool_call_id="call-1",
        action_hash="a" * 64,
        display=ApprovalDisplay(title="执行命令", summary="离线工作区"),
        reason="需要你的明确决定。",
        allowed_options=("deny", "once"),
    )
    return ApprovalInterruptPayload(
        action_requests=[{"name": "execute", "args": action.model_dump(mode="json")}],
        review_configs=[
            {"action_name": "execute", "allowed_decisions": ["approve", "reject"]}
        ],
    )


class FakeStateClient:
    def __init__(self, snapshot: PendingApprovalSnapshot | None) -> None:
        self.snapshot = snapshot
        self.calls = 0

    async def read_pending(self, _thread_id: UUID) -> PendingApprovalSnapshot | None:
        self.calls += 1
        return self.snapshot


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", [None, "completed-sibling", "running", "attempt", "unreadable", "checkpoint", "unbound"])
async def test_failed_resume_claim_can_end_only_with_exact_pre_dispatch_proof(monkeypatch, fault):
    from types import SimpleNamespace

    import src.interfaces.langgraph.approval_resume as resume
    from src.interfaces.langgraph.thread_execution_contract import EndTaskRequestV1

    thread = uuid4()
    snapshot = PendingApprovalSnapshot(
        thread, effective(thread),
        (PendingApprovalInterrupt("real-interrupt", payload()),),
        checkpoint_id="pending-checkpoint",
    )
    identity = SimpleNamespace(tool_call_id="call-1")
    checked = []

    class State(FakeStateClient):
        async def resume_failed_before_dispatch(self, thread_id, run_id):
            checked.append((thread_id, run_id))
            return fault != "running"

        async def read_attempt(self, action):
            assert action is identity
            if fault == "unreadable":
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            return SimpleNamespace(state="completed") if fault in {"attempt", "completed-sibling"} else None

        async def _get_state(self, thread_id):
            # Reaching the existing intent is enough here: no graph write or
            # engineering action is allowed in this boundary test.
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")

    monkeypatch.setattr(resume, "_end_group", lambda pending: ({"call-1"}, (identity,), {"call-1"} if fault == "completed-sibling" else set()))
    coordinator = ApprovalResumeCoordinator(State(snapshot))
    claim = await coordinator.validate_and_claim(thread, {"real-interrupt": response()})
    run_id = uuid4()
    if fault != "unbound":
        await coordinator.bind_accepted_resume(claim, f"/threads/{thread}/runs/{run_id}")
    if fault == "checkpoint":
        coordinator._state_client.snapshot = PendingApprovalSnapshot(
            thread, snapshot.effective_run_context, snapshot.interrupts,
            checkpoint_id="different-checkpoint",
        )
    request = EndTaskRequestV1(
        threadId=str(thread), checkpointId=coordinator._state_client.snapshot.checkpoint_id,
        interruptIds=["real-interrupt"], requestId=str(uuid4()),
    )
    if fault not in {None, "completed-sibling"}:
        with pytest.raises(ApprovalResumeError, match="APPROVAL_RESPONSE_CONFLICT"):
            await coordinator.end_task(request)
        assert not coordinator._ending
    else:
        # A deliberately incomplete presentation snapshot retains an unverifiable
        # end intent; the accepted Respond is never replayable.
        result = await coordinator.end_task(request)
        assert result.status == "ending"
        assert thread in coordinator._ending
        with pytest.raises(ApprovalResumeError):
            await coordinator.validate_and_claim(thread, {"real-interrupt": response()})
    assert (thread, ("real-interrupt",)) in coordinator._claimed
    if fault not in {"unbound", "checkpoint"}:
        assert checked == [(thread, run_id)]


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", [None, "thread", "run", "success", "timeout", "interrupted", "pending", "running", "unreadable"])
async def test_failed_resume_proof_reads_exact_official_run_and_requires_quiescence(fault):
    from types import SimpleNamespace

    thread, run_id = uuid4(), uuid4()
    calls = []

    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, thread_id, requested_run):
            calls.append((thread_id, requested_run))
            if fault == "unreadable":
                raise TimeoutError()
            return {"thread_id": str(uuid4()) if fault == "thread" else str(thread),
                    "run_id": str(uuid4()) if fault == "run" else str(run_id),
                    "status": fault if fault in {"success", "timeout", "interrupted"} else "error"}
        async def list(self, thread_id, *, status, limit):
            return [{"status":status}] if fault == status else []

    client = Client()
    client.runs = client
    state = ApprovalStateClient(SimpleNamespace())
    state._client = lambda: client
    assert await state.resume_failed_before_dispatch(thread, run_id) is (fault is None)
    assert calls == [(str(thread), str(run_id))]


@pytest.mark.asyncio
async def test_resume_binding_accepts_a_later_task_after_old_end_and_prunes_stale_claims():
    from types import SimpleNamespace

    thread = uuid4()
    state = FakeStateClient(PendingApprovalSnapshot(
        thread, effective(thread), (PendingApprovalInterrupt("later", payload()),),
        checkpoint_id="later-checkpoint",
    ))
    coordinator = ApprovalResumeCoordinator(state)
    coordinator._ending[thread] = SimpleNamespace(result="ended")
    claim = await coordinator.validate_and_claim(thread, {"later":response()})
    run_id = uuid4()
    await coordinator.bind_accepted_resume(claim, f"/threads/{thread}/runs/{run_id}")
    assert coordinator._accepted_resumes[(thread, ("later",))] == (run_id, "later-checkpoint")
    state.snapshot = None
    with pytest.raises(ApprovalResumeError, match="APPROVAL_INTERRUPT_STALE"):
        await coordinator.validate_and_claim(thread, {"later":response()})
    assert not coordinator._accepted_resumes


@pytest.mark.asyncio
@pytest.mark.parametrize("location", [None, "37", "https://invalid.test/threads/{thread}/runs/{run}", "/threads/{other}/runs/{run}", "/threads/{thread}/runs/{run}?retry=1", "/threads/{thread}/runs/{run}/stream"])
async def test_resume_binding_does_not_infer_a_run_from_invalid_official_location(location):
    thread, run_id = uuid4(), uuid4()
    state = FakeStateClient(PendingApprovalSnapshot(
        thread, effective(thread), (PendingApprovalInterrupt("pending", payload()),),
        checkpoint_id="checkpoint",
    ))
    coordinator = ApprovalResumeCoordinator(state)
    claim = await coordinator.validate_and_claim(thread, {"pending":response()})
    if location:
        location = location.format(thread=thread, run=run_id, other=uuid4())
    await coordinator.bind_accepted_resume(claim, location)
    assert not coordinator._accepted_resumes
    assert (thread, ("pending",)) in coordinator._claimed


def response() -> ApprovalInterruptResponse:
    return ApprovalInterruptResponse.model_validate(
        {
            "decisions": [{"type": "approve"}],
        }
    )


@pytest.mark.asyncio
async def test_coordinator_requires_the_complete_current_interrupt_set() -> None:
    thread_id = uuid4()
    state = FakeStateClient(
        PendingApprovalSnapshot(
            thread_id=thread_id,
            effective_run_context=effective(thread_id),
            interrupts=(
                PendingApprovalInterrupt(
                    interrupt_id="real-interrupt", payload=payload()
                ),
            ),
        )
    )
    coordinator = ApprovalResumeCoordinator(state)

    claim = await coordinator.validate_and_claim(
        thread_id, {"real-interrupt": response()}
    )

    assert claim.thread_id == thread_id
    assert claim.responses == {"real-interrupt": response()}
    with pytest.raises(ApprovalResumeError, match="APPROVAL_RESPONSE_CONFLICT"):
        await coordinator.validate_and_claim(thread_id, {"real-interrupt": response()})
    with pytest.raises(ApprovalResumeError, match="APPROVAL_RESPONSE_INVALID"):
        await ApprovalResumeCoordinator(state).validate_and_claim(thread_id, {})


@pytest.mark.asyncio
async def test_state_client_reads_only_a_strict_current_approval_snapshot() -> None:
    thread_id = uuid4()
    environment = PermissionProfileControlEnvironment(
        agent_server_url="http://127.0.0.1:2024",
        agent_server_runtime_token=SecretStr("runtime-token"),
    )

    class ResponseClient(ApprovalStateClient):
        async def _get_state(self, requested_thread_id: UUID):
            assert requested_thread_id == thread_id
            return {
                "values": {
                    "effective_run_context": effective(thread_id).storage_value()
                },
                "tasks": [
                    {
                        "interrupts": [
                            {
                                "id": "real-interrupt",
                                "value": payload().model_dump(mode="json"),
                            }
                        ]
                    }
                ],
            }

    snapshot = await ResponseClient(environment).read_pending(thread_id)

    assert snapshot is not None
    assert snapshot.thread_id == thread_id
    assert snapshot.interrupts[0].payload == payload()


@pytest.mark.asyncio
async def test_state_client_reads_only_a_task_bound_draft_reference() -> None:
    thread_id = uuid4()
    base_context = effective(thread_id)
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=base_context.logical_run_id,
        overlay_version=4,
        interrupt_id="sealed-stage-1",
    )
    context = base_context.model_copy(
        update={
            "workspace_task_id": reference.task_id,
            "workspace_overlay_version": 3,
        }
    )
    environment = PermissionProfileControlEnvironment(
        agent_server_url="http://127.0.0.1:2024",
        agent_server_runtime_token=SecretStr("runtime-token"),
    )

    class ResponseClient(ApprovalStateClient):
        async def _get_state(self, requested_thread_id: UUID):
            assert requested_thread_id == thread_id
            return {
                "values": {
                    "effective_run_context": context.storage_value(),
                    "workspace_draft": reference.storage_value(),
                },
                "tasks": [
                    {
                        "interrupts": [
                            {
                                "id": "real-interrupt",
                                "value": payload().model_dump(mode="json"),
                            }
                        ]
                    }
                ],
            }

    snapshot = await ResponseClient(environment).read_pending(thread_id)
    assert snapshot is not None
    assert snapshot.workspace_draft == reference


@pytest.mark.parametrize("config", [None, {"max_concurrency": 99, "tags": ["protocol-resume"]}])
def test_auth_first_middleware_rejects_normal_send_and_forwards_one_valid_resume_with_sync_durability(
    monkeypatch: pytest.MonkeyPatch,
    config,
) -> None:
    thread_id = uuid4()
    state = FakeStateClient(
        PendingApprovalSnapshot(
            thread_id=thread_id,
            effective_run_context=effective(thread_id),
            interrupts=(PendingApprovalInterrupt("real-interrupt", payload()),),
        )
    )
    coordinator = ApprovalResumeCoordinator(state)
    accepted: list[dict[str, object]] = []

    async def command(_request: Request) -> JSONResponse:
        raise AssertionError("approval resumes must not use the async protocol route")

    async def run(request: Request) -> JSONResponse:
        accepted.append(
            {
                "path": request.url.path,
                "body": await request.json(),
            }
        )
        return JSONResponse({"ok": True})

    app = Starlette(
        routes=[
            Route("/threads/{thread_id}/commands", command, methods=["POST"]),
            Route("/threads/{thread_id}/runs", run, methods=["POST"]),
        ]
    )
    app.add_middleware(ApprovalResumeMiddleware, coordinator=coordinator)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    valid = {
        "id": 1,
        "method": "input.respond",
        "params": {
            "namespace": [],
            "interrupt_id": "real-interrupt",
            "response": response().official_response(),
        },
    }
    if config is not None:
        valid["params"]["config"] = config
    with TestClient(app) as client:
        blocked = client.post(
            f"/threads/{thread_id}/commands",
            headers={"authorization": "Bearer ui-token"},
            json={"id": 2, "method": "run.start", "params": {}},
        )
        forwarded = client.post(
            f"/threads/{thread_id}/commands",
            headers={"authorization": "Bearer ui-token"},
            json=valid,
        )

    assert blocked.status_code == 409
    assert forwarded.status_code == 200
    assert forwarded.json() == {
        "type": "success",
        "id": 1,
        "result": {},
        "meta": {},
    }
    assert accepted == [
        {
            "path": f"/threads/{thread_id}/runs",
            "body": {
                "assistant_id": "agent",
                "command": {
                    "resume": {"real-interrupt": response().official_response()},
                    "update": {"thread_approval_grants": []},
                },
                "durability": "sync",
                "config": {"max_concurrency": 3, **({"tags": ["protocol-resume"]} if config else {})},
            },
        }
    ]


def test_user_input_routes_cannot_cross_resume_approval(monkeypatch):
    from src.agent.tools.user_input_contract import UserInputArgs, build_prompt

    thread_id = uuid4()
    context = effective(thread_id)
    prompt = build_prompt(
        UserInputArgs.model_validate({"questions": [{"title": "Which?"}]}),
        thread_id=thread_id, logical_run_id=context.logical_run_id,
        tool_call_id="question-call", mode="blocking",
    )
    state = FakeStateClient(PendingApprovalSnapshot(
        thread_id=thread_id, effective_run_context=context,
        interrupts=(PendingApprovalInterrupt("current-question", prompt),),
    ))
    accepted = []

    async def run(request):
        accepted.append((await request.json())["command"])
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/threads/{thread_id}/runs", run, methods=["POST"])])
    app.add_middleware(ApprovalResumeMiddleware, coordinator=ApprovalResumeCoordinator(state))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")

    def submit(client, answer):
        return client.post(f"/threads/{thread_id}/commands",
            headers={"authorization": "Bearer ui-token"}, json={
                "id": 1, "method": "input.respond", "params": {
                    "namespace": [], "interrupt_id": "current-question", "response": answer,
                },
            })

    reply = {"requestId": str(prompt.requestId), "messageId": str(uuid4()), "result": {"kind": "skipped"}}
    with TestClient(app) as client:
        assert submit(client, response().official_response()).status_code == 422
        assert submit(client, {**reply, "requestId": str(uuid4())}).status_code == 422
        assert submit(client, reply).status_code == 200
        assert submit(client, reply).status_code == 409
    assert accepted == [{"resume": {"current-question": reply}}]


def test_auth_first_middleware_rejects_duplicate_parallel_response_entries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    thread_id = uuid4()
    state = FakeStateClient(
        PendingApprovalSnapshot(
            thread_id=thread_id,
            effective_run_context=effective(thread_id),
            interrupts=(PendingApprovalInterrupt("real-interrupt", payload()),),
        )
    )

    async def command(_request: Request) -> JSONResponse:
        raise AssertionError("a duplicate response must not reach the graph")

    app = Starlette(
        routes=[Route("/threads/{thread_id}/commands", command, methods=["POST"])]
    )
    app.add_middleware(
        ApprovalResumeMiddleware,
        coordinator=ApprovalResumeCoordinator(state),
    )
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    item = {
        "namespace": [],
        "interrupt_id": "real-interrupt",
        "response": response().official_response(),
    }
    with TestClient(app) as client:
        duplicate = client.post(
            f"/threads/{thread_id}/commands",
            headers={"authorization": "Bearer ui-token"},
            json={
                "id": 1,
                "method": "input.respond",
                "params": {"responses": [item, item]},
            },
        )

    assert duplicate.status_code == 422
    assert duplicate.json() == {"error": {"category": "APPROVAL_RESPONSE_INVALID"}}


@pytest.mark.asyncio
async def test_twenty_concurrent_response_races_accept_exactly_one_claim() -> None:
    async def answer(coordinator, thread_id, barrier):
        await barrier.wait()
        return await coordinator.validate_and_claim(
            thread_id, {"real-interrupt": response()}
        )

    for _ in range(20):
        thread_id = uuid4()
        client = FakeStateClient(
            PendingApprovalSnapshot(
                thread_id,
                effective(thread_id),
                (PendingApprovalInterrupt("real-interrupt", payload()),),
            )
        )
        coordinator = ApprovalResumeCoordinator(client)
        barrier = asyncio.Barrier(2)

        results = await asyncio.gather(
            answer(coordinator, thread_id, barrier),
            answer(coordinator, thread_id, barrier),
            return_exceptions=True,
        )
        assert sum(not isinstance(item, BaseException) for item in results) == 1
        errors = [item for item in results if isinstance(item, ApprovalResumeError)]
        assert len(errors) == 1 and errors[0].category == "APPROVAL_RESPONSE_CONFLICT"


@pytest.mark.parametrize("suffix", ["runs", "runs/wait", "runs/stream"])
def test_official_runs_cannot_bypass_pending_validation(monkeypatch, suffix) -> None:
    thread_id = uuid4()
    client = FakeStateClient(
        PendingApprovalSnapshot(
            thread_id,
            effective(thread_id),
            (PendingApprovalInterrupt("real-interrupt", payload()),),
        )
    )
    accepted = []

    async def endpoint(request):
        accepted.append(await request.json())
        return JSONResponse({"ok": True})

    app = Starlette(
        routes=[Route("/threads/{thread_id}/" + suffix, endpoint, methods=["POST"])]
    )
    app.add_middleware(
        ApprovalResumeMiddleware, coordinator=ApprovalResumeCoordinator(client)
    )
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    url = f"/threads/{thread_id}/{suffix}"
    valid = {
        "assistant_id": "agent",
        "command": {"resume": {"real-interrupt": response().official_response()}},
        "durability": "sync",
        "config": {"max_concurrency": 99, "tags": ["resume"], "recursion_limit": 41},
    }
    with TestClient(app, headers={"Authorization": "Bearer ui-token"}) as http:
        assert (
            http.post(
                url, json={"assistant_id": "agent", "input": {"messages": []}}
            ).status_code
            == 409
        )
        assert (
            http.post(url, json={**valid, "checkpoint_id": "forged"}).status_code == 422
        )
        assert (
            http.post(
                url,
                json={
                    **valid,
                    "command": {
                        "resume": {
                            "interrupt_id": [],
                            "decisions": [],
                        }
                    },
                },
            ).status_code
            == 422
        )
        assert (
            http.post(
                url, json={**valid, "command": {"update": {"execution_permits": []}}}
            ).status_code
            == 422
        )
        assert http.post(url, json=valid).status_code == 200
        assert accepted[-1]["config"] == {
            "max_concurrency": 3, "tags": ["resume"], "recursion_limit": 41}
        assert http.post(url, json=valid).status_code == 409
    assert accepted == [
        {
            **valid,
            "command": {**valid["command"], "update": {"thread_approval_grants": []}},
            "config": {**valid["config"], "max_concurrency": 3},
        }
    ]


def test_approval_resume_restores_the_admitted_model_and_effort(monkeypatch) -> None:
    from types import SimpleNamespace
    from src.interfaces.langgraph import approval_resume

    thread_id = uuid4()
    reference = "ps_" + "1" * 32
    context = AgentRuntimeContext(model="openai:gpt-6-luna", reasoning_effort="medium")
    monkeypatch.setattr(
        approval_resume,
        "resolve_logical_scope",
        lambda ref, thread: SimpleNamespace(runtime_context=context)
        if (ref, thread) == (reference, thread_id)
        else pytest.fail("wrong Run scope"),
    )
    claim = approval_resume.ApprovalResumeClaim(
        thread_id,
        PendingApprovalSnapshot(
            thread_id,
            effective(thread_id).model_copy(update={"plugin_scope_ref": reference}),
            (),
        ),
        {},
        (),
    )
    request = Request({"type": "http", "path": f"/threads/{thread_id}/commands", "headers": []})
    approval_resume._rewrite_resume_as_sync_run(
        request, claim, {"configurable": {"__event_streaming_v2": True}}
    )
    body = json.loads(request._body)
    assert "context" not in body
    assert body["config"]["configurable"] == {
        "__event_streaming_v2": True,
        **context.model_dump(),
    }


@pytest.mark.parametrize("options, expected", [({}, True), ({"raise_error": False}, False)])
def test_installed_sdk_resume_preserves_strict_raise_error(monkeypatch, options, expected):
    from langgraph_sdk.client import SyncLangGraphClient

    thread = uuid4()
    state = FakeStateClient(PendingApprovalSnapshot(
        thread, effective(thread), (PendingApprovalInterrupt("real-interrupt", payload()),),
    ))
    forwarded = []

    async def endpoint(request):
        forwarded.append(await request.json())
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/threads/{thread_id}/runs/wait", endpoint, methods=["POST"])])
    app.add_middleware(ApprovalResumeMiddleware, coordinator=ApprovalResumeCoordinator(state))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    with TestClient(app, headers={"Authorization": "Bearer ui-token"}) as http:
        sdk = SyncLangGraphClient(http)
        assert sdk.runs.wait(
            str(thread), "agent", command={"resume": {"real-interrupt": response().official_response()}},
            durability="sync", **options,
        ) == {"ok": True}
    assert len(forwarded) == 1
    assert forwarded[0]["raise_error"] is expected
    assert forwarded[0]["durability"] == "sync"
    assert forwarded[0]["command"]["update"] == {"thread_approval_grants": []}


@pytest.mark.parametrize("invalid", [0, 1, "true", None, {}, []])
def test_resume_rejects_non_boolean_raise_error_before_claim(monkeypatch, invalid):
    thread = uuid4()
    state = FakeStateClient(PendingApprovalSnapshot(
        thread, effective(thread), (PendingApprovalInterrupt("real-interrupt", payload()),),
    ))

    async def endpoint(request):
        raise AssertionError("invalid SDK option reached the graph")

    app = Starlette(routes=[Route("/threads/{thread_id}/runs/wait", endpoint, methods=["POST"])])
    app.add_middleware(ApprovalResumeMiddleware, coordinator=ApprovalResumeCoordinator(state))
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    with TestClient(app, headers={"Authorization": "Bearer ui-token"}) as http:
        rejected = http.post(f"/threads/{thread}/runs/wait", json={
            "assistant_id": "agent", "durability": "sync", "raise_error": invalid,
            "command": {"resume": {"real-interrupt": response().official_response()}},
        })
    assert rejected.status_code == 422
    assert rejected.json() == {"error": {"category": "APPROVAL_RESPONSE_INVALID"}}
    assert state.calls == 0


@pytest.mark.asyncio
async def test_unauthenticated_body_is_not_read(monkeypatch) -> None:
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    state = FakeStateClient(None)
    middleware = ApprovalResumeMiddleware(
        Starlette(), coordinator=ApprovalResumeCoordinator(state)
    )
    sent = []

    async def receive():
        raise AssertionError("unauthorized body must not be consumed")

    async def send(message):
        sent.append(message)

    await middleware(
        {
            "type": "http",
            "method": "POST",
            "path": f"/threads/{uuid4()}/commands",
            "headers": [],
        },
        receive,
        send,
    )
    assert sent[0]["status"] == 403
    assert state.calls == 0


@pytest.mark.parametrize(
    "key",
    [
        "effective_run_context",
        "execution_permits",
        "thread_approval_grants",
        "pending_permission_actions",
        "web_dispatch_proof",
    ],
)
@pytest.mark.parametrize("protocol", [False, True])
def test_run_input_cannot_inject_permission_authority(monkeypatch, key, protocol):
    thread = uuid4()

    async def endpoint(request):
        raise AssertionError("untrusted authority reached graph")

    app = Starlette(
        routes=[Route("/threads/{thread_id}/{operation}", endpoint, methods=["POST"])]
    )
    app.add_middleware(
        ApprovalResumeMiddleware,
        coordinator=ApprovalResumeCoordinator(FakeStateClient(None)),
    )
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-token")
    body = {"assistant_id": "agent", "input": {"messages": [], key: []}}
    if protocol:
        body = {"id": 1, "method": "run.start", "params": body}
    with TestClient(app, headers={"Authorization": "Bearer ui-token"}) as client:
        assert (
            client.post(
                f"/threads/{thread}/" + ("commands" if protocol else "runs"), json=body
            ).status_code
            == 422
        )


@pytest.mark.parametrize(
    "corruption", [None, "logical-run", "profile", "args", "missing-identity"]
)
def test_end_group_uses_latest_whole_ai_and_current_gate_authority(corruption):
    from src.agent.approvals.normalizer import ActionNormalizer
    from src.agent.approvals.types import ActionIdentity
    from src.interfaces.langgraph.approval_resume import _end_group

    thread = uuid4()
    context = effective(thread)
    calls = [
        {"id": "call-1", "name": "execute", "args": {"command": "echo end-test"}},
        {
            "id": "call-2",
            "name": "read_file",
            "args": {"file_path": "/workspace/readme.md"},
        },
    ]
    evaluations = []
    for call in calls:
        action = ActionNormalizer().normalize(call)
        identity = ActionIdentity(
            str(context.logical_run_id),
            str(thread),
            call["id"],
            str(context.workspace_id),
            1,
            1,
            action.normalized_action_hash,
        )
        evaluations.append(
            {"identity": identity.storage_value(), "action": action.storage_value()}
        )
    public = payload().model_dump(mode="json")
    public["action_requests"][0]["args"]["action_hash"] = evaluations[0]["identity"][
        "normalizedActionHash"
    ]
    if corruption == "logical-run":
        evaluations[1]["identity"]["logicalRunId"] = str(uuid4())
    if corruption == "profile":
        evaluations[1]["identity"]["permissionProfileRevision"] = 2
    if corruption == "args":
        calls[1] = {**calls[1], "args": {"file_path": "/workspace/another.md"}}
    if corruption == "missing-identity":
        evaluations[1]["identity"] = None
    snapshot = PendingApprovalSnapshot(
        thread,
        context,
        (
            PendingApprovalInterrupt(
                "current-interrupt", ApprovalInterruptPayload.model_validate(public)
            ),
        ),
        pending_actions=(evaluations[0],),
        messages=(
            {"type": "ai", "tool_calls": [calls[0]]},
            {"type": "tool", "tool_call_id": "call-1", "content": "historical-success"},
            {"type": "ai", "tool_calls": calls},
        ),
        permission_evaluations=tuple(evaluations),
    )
    if corruption:
        with pytest.raises(ValueError):
            _end_group(snapshot)
    else:
        group, identities, completed = _end_group(snapshot)
        assert group == {"call-1", "call-2"}
        assert {identity.tool_call_id for identity in identities} == {
            "call-1",
            "call-2",
        }
        assert completed == set()


@pytest.mark.asyncio
async def test_new_message_admission_waits_for_the_existing_coordinator_guard(
    monkeypatch,
):
    import asyncio

    thread = uuid4()
    state = FakeStateClient(None)
    coordinator = ApprovalResumeCoordinator(state)
    lock = coordinator._locks.setdefault(thread, asyncio.Lock())
    reached = asyncio.Event()

    async def accept(request):
        reached.set()
        return JSONResponse({})

    app = Starlette(routes=[Route(f"/threads/{thread}/runs", accept, methods=["POST"])])
    app.add_middleware(ApprovalResumeMiddleware, coordinator=coordinator)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "isolated-ui")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:2024"
    ) as client:
        await lock.acquire()
        task = asyncio.create_task(
            client.post(
                f"/threads/{thread}/runs",
                json={"input": {"messages": []}},
                headers={"authorization": "Bearer isolated-ui"},
            )
        )
        try:
            try:
                await asyncio.wait_for(reached.wait(), timeout=0.1)
            except TimeoutError:
                pass
            assert not reached.is_set(), (
                "ordinary admission bypassed the end/Respond guard"
            )
        finally:
            lock.release()
            assert (await task).status_code == 200


@pytest.mark.parametrize(
    "changed",
    [
        None,
        "id",
        "content",
        "tool-args",
        "reasoning",
        "response-metadata",
        "extra-metadata",
        "tool-status",
        "artifact",
    ],
)
def test_end_history_uses_official_message_normalization_without_losing_facts(changed):
    from copy import deepcopy
    from types import SimpleNamespace

    from src.interfaces.langgraph.approval_resume import _verified_history

    context = effective(uuid4())
    before = {
        "type": "ai",
        "id": "stable-ai",
        "content": "answer",
        "additional_kwargs": {
            "invalid_tool_calls": [],
            "usage_metadata": None,
            "reasoning_content": "keep reasoning",
        },
        "response_metadata": {},
        "tool_calls": [
            {
                "id": "call-1",
                "name": "execute",
                "args": {"command": "echo original"},
                "type": "tool_call",
            }
        ],
        "invalid_tool_calls": [],
        "usage_metadata": None,
    }
    after = deepcopy(before)
    after["additional_kwargs"] = {"reasoning_content": "keep reasoning"}
    if changed == "content":
        after["content"] = "changed"
    if changed == "tool-args":
        after["tool_calls"][0]["args"] = {"command": "changed"}
    if changed == "reasoning":
        after["additional_kwargs"]["reasoning_content"] = "lost"
    if changed == "id":
        after["id"] = "different-ai"
    if changed == "response-metadata":
        after["response_metadata"] = {"changed": "fact"}
    if changed == "extra-metadata":
        after["additional_kwargs"]["vendor_fact"] = {"changed": True}
    if changed in {"tool-status", "artifact"}:
        before = {
            "type": "tool",
            "id": "stable-tool",
            "tool_call_id": "call-1",
            "content": "completed",
            "status": "success",
            "artifact": {"result": "original"},
        }
        after = deepcopy(before)
        if changed == "tool-status":
            after["status"] = "error"
        else:
            after["artifact"] = {"result": "changed"}
    intent = SimpleNamespace(
        snapshot=SimpleNamespace(
            effective_run_context=context, messages=(before,), thread_grants=()
        )
    )
    state = {
        "values": {
            "effective_run_context": context.storage_value(),
            "messages": [after],
            "thread_approval_grants": [],
        }
    }
    assert _verified_history(intent, state) is (changed is None)


@pytest.mark.asyncio
@pytest.mark.parametrize("own_receipt", [False, True])
async def test_completed_error_text_does_not_identify_an_end_receipt(
    monkeypatch, own_receipt
):
    from types import SimpleNamespace
    from uuid import NAMESPACE_URL, uuid5

    from src.agent.approvals.types import ActionIdentity
    from src.interfaces.langgraph.thread_execution_contract import EndTaskRequestV1
    from src.interfaces.langgraph.approval_resume import _EndIntent
    from src.agent.workspace.session import WorkspaceExecutionSession

    thread = uuid4()
    context = effective(thread)
    request = EndTaskRequestV1(
        threadId=str(thread),
        checkpointId="original-checkpoint",
        interruptIds=["interrupt"],
        requestId=str(uuid4()),
    )
    message_id = (
        str(
            uuid5(
                NAMESPACE_URL,
                f"task-end:{thread}:{context.logical_run_id}:{request.checkpointId}:call-1",
            )
        )
        if own_receipt
        else str(uuid4())
    )
    completed = {
        "type": "tool",
        "id": message_id,
        "content": "User abandoned; not executed",
        "tool_call_id": "call-1",
        "status": "error",
    }
    snapshot = PendingApprovalSnapshot(
        thread,
        context,
        (),
        messages=(completed,),
        checkpoint_id=request.checkpointId,
        writer="pause",
    )
    identity = ActionIdentity(
        str(context.logical_run_id),
        str(thread),
        "call-1",
        str(context.workspace_id),
        1,
        1,
        "a" * 64,
    )
    values = {
        "messages": [completed],
        "effective_run_context": context.storage_value(),
        "thread_approval_grants": [],
        "pending_permission_actions": [],
        "execution_permits": [],
    }
    writes = []

    class Client:
        async def _get_state(self, thread_id):
            return {'checkpoint':{'checkpoint_id':request.checkpointId},'values':values,'next':[],'tasks':[],'interrupts':[]}
        async def is_quiescent(self, thread_id): return True
        async def read_attempt(self, identity): return SimpleNamespace(state='completed')
        async def update_for_end(self, thread_id, checkpoint, patch, as_node):
            writes.append(patch)
            return {'checkpoint':{'checkpoint_id':'next-checkpoint'},'values':values,'next':[],'tasks':[],'interrupts':[]}
    async def incomplete_owner(pending): return False
    monkeypatch.setattr(WorkspaceExecutionSession, 'abandon_pending_draft', incomplete_owner)
    coordinator = ApprovalResumeCoordinator(Client())
    coordinator._ending[thread] = _EndIntent(request, snapshot, {'messages':[completed],'pending_permission_actions':[],'execution_permits':[]}, request.checkpointId, (identity,))
    result = await coordinator.end_task(request)
    assert (writes[0] is None) is own_receipt
    assert result.status == ('externalResultUnknown' if own_receipt else 'ending')
