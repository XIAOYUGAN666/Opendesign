from __future__ import annotations

import asyncio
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

from app.agent.approval_state import (
    ApprovalStateClient,
    ApprovalStateError,
    PendingApprovalInterrupt,
    PendingApprovalSnapshot,
    _read_state_response,
    _state_request_timeout,
)
from app.agent.params.middleware.approval.interrupts import (
    ApprovalActionRequest,
    ApprovalDisplay,
    ApprovalInterruptPayload,
    ApprovalInterruptResponse,
)
from app.agent.run_context import EffectiveRunContext
from app.workspace_runtime.environment import PermissionProfileControlEnvironment
from app.security.approval_resume import (
    ApprovalResumeCoordinator,
    ApprovalResumeError,
    ApprovalResumeMiddleware,
)
from app.workspace_runtime.workspace_draft import DraftReference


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
        "app.agent.approval_state.httpx.AsyncClient",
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
        "app.agent.approval_state.httpx.AsyncClient",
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
        "app.agent.approval_state.httpx.AsyncClient",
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
        "app.agent.approval_state.httpx.AsyncClient",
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
