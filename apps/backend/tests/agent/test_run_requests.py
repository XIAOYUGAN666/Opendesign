import pytest

from src.interfaces.langgraph.run_requests import RunRequestMiddleware
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient


async def echo(request: Request):
    return JSONResponse(await request.json())


@pytest.mark.parametrize("path,body", [
    ("/threads/t/runs", {"config": {"configurable": {"plugin_scope_ref": "forged"}}}),
    ("/threads/t/runs/stream", {"context": {"pluginScopeRef": "forged"}}),
    ("/threads/t/runs/wait", {"input": {"effective_run_context": {"pluginScopeRef": "forged"}}}),
    ("/threads/t/commands", {"method": "run.start", "params": {"command": {"update": {"plugin_scope_ref": "forged"}}}}),
    ("/threads/t/state", {"values": {"effective_run_context": {"pluginScopeRef": "forged"}}}),
    ("/threads", {"supersteps": [[{"values": {"pluginScopeRef": "forged"}}]]}),
])
def test_all_public_inputs_reject_scope_injection(path, body):
    app = Starlette(routes=[Route(path, echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        response = client.post(path, json=body)
        assert response.status_code == 422
        assert response.json()["error"]["category"] == "SERVER_PLUGIN_SCOPE_FORBIDDEN"


@pytest.mark.parametrize("suffix", ["runs", "runs/wait", "runs/stream"])
def test_every_public_thread_run_normalizes_config(suffix):
    path = f"/threads/00000000-0000-0000-0000-000000000001/{suffix}"
    app = Starlette(routes=[Route(path, echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        response = client.post(path, json={"assistant_id": "agent", "input": {"messages": []},
            "config": {"max_concurrency": 99, "tags": ["keep"], "configurable": {"key": "keep"}}})
        assert response.status_code == 200
        assert response.json()["config"] == {
            "max_concurrency": 3, "tags": ["keep"], "configurable": {"key": "keep"}}
        assert client.post(path, json={"config": []}).status_code == 422


def test_protocol_start_normalizes_official_params_without_creating_a_route():
    path = "/threads/00000000-0000-0000-0000-000000000001/commands"
    app = Starlette(routes=[Route(path, echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        result = client.post(path, json={"id": 1, "method": "run.start", "params": {
            "assistant_id": "agent", "config": {"max_concurrency": 20}}}).json()
        assert result["params"]["config"]["max_concurrency"] == 3


def test_read_history_and_unrelated_routes_are_not_rewritten():
    app = Starlette(routes=[Route("/other", echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        assert client.post("/other", json={"config": []}).json() == {"config": []}


@pytest.mark.parametrize("mode", ["events", "debug", ["values", "events"]])
def test_public_run_cannot_request_raw_model_events_or_debug(mode):
    path = "/threads/00000000-0000-0000-0000-000000000001/runs/stream"
    app = Starlette(routes=[Route(path, echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        assert client.post(path, json={"stream_mode": mode}).status_code == 422


@pytest.mark.parametrize("path,body", [
    ("/threads/t/state", {"values": {"ui": []}}),
    ("/threads", {"supersteps": [[{"values": {"messages": [{"role": "tool", "content": "fake", "artifact": {"verified_sources": []}}]}}]]}),
])
def test_checkpoint_write_and_initial_supersteps_cannot_seed_server_presentation(path, body):
    app = Starlette(routes=[Route(path, echo, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        assert client.post(path, json=body).status_code == 422


@pytest.mark.parametrize("query", ["stream_mode=debug", "stream_mode=events", "stream_mode=[]", "stream_mode=values&stream_mode=debug"])
def test_join_stream_cannot_replay_raw_internal_channels(query):
    path = "/threads/t/runs/r/stream"
    async def query_echo(request):
        return JSONResponse(dict(request.query_params))
    app = Starlette(routes=[Route(path, query_echo, methods=["GET"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        assert client.get(path + "?" + query).status_code == 422


def test_default_join_stream_uses_safe_public_modes():
    path = "/threads/t/runs/r/stream"
    async def query_echo(request):
        return JSONResponse(dict(request.query_params))
    app = Starlette(routes=[Route(path, query_echo, methods=["GET"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app) as client:
        response = client.get(path)
        assert "debug" not in response.json()["stream_mode"]
        assert "messages-tuple" in response.json()["stream_mode"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value", [{}, {"thread_id": "not-a-uuid"}, {"thread_id": None}]
)
async def test_runtime_search_requires_explicit_uuid_thread(value):
    from types import SimpleNamespace

    from src.interfaces.langgraph.auth import allow_thread_search

    assert (
        await allow_thread_search(
            SimpleNamespace(user=SimpleNamespace(identity="runtime")), value
        )
        is False
    )


@pytest.mark.asyncio
async def test_runtime_search_revalidates_exact_binding_and_current_schema(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    import src.interfaces.langgraph.auth as security
    from src.agent.workspace.thread_binding import ThreadBinding, binding_filter
    from langgraph_sdk import Auth

    thread, workspace = uuid4(), uuid4()
    ctx = SimpleNamespace(user=SimpleNamespace(identity="runtime"))
    bound = ThreadBinding(workspace, 1)
    calls = []

    async def metadata(requested):
        assert requested == thread
        return {"graph_schema_version": security.GRAPH_SCHEMA_VERSION}, bound

    async def validate(binding):
        calls.append(binding)

    monkeypatch.setattr(security, "_bound_thread_metadata", metadata)
    monkeypatch.setattr(security, "_revalidate_binding", validate)
    assert await security.allow_thread_search(
        ctx, {"thread_id": thread, "metadata": {}}
    ) == binding_filter(bound)
    assert calls == [bound]
    assert (
        await security.allow_thread_search(
            ctx, {"thread_id": thread, "metadata": {"workspace_id": str(uuid4())}}
        )
        is False
    )

    async def stale(requested):
        return {}, bound

    monkeypatch.setattr(security, "_bound_thread_metadata", stale)
    with pytest.raises(Auth.exceptions.HTTPException):
        await security.allow_thread_search(ctx, {"thread_id": thread})
    monkeypatch.setattr(security, "_bound_thread_metadata", metadata)

    async def invalid(binding):
        raise Auth.exceptions.HTTPException(
            status_code=409, detail="WORKSPACE_BINDING_CHANGED"
        )

    monkeypatch.setattr(security, "_revalidate_binding", invalid)
    with pytest.raises(Auth.exceptions.HTTPException):
        await security.allow_thread_search(ctx, {"thread_id": thread})


@pytest.mark.asyncio
async def test_cancel_marker_is_exact_and_never_authorizes_state_or_other_runs(
    monkeypatch,
):
    from types import SimpleNamespace
    from uuid import uuid4

    import src.interfaces.langgraph.auth as security
    from src.agent.workspace.thread_binding import ThreadBinding, binding_filter

    thread, run, workspace = uuid4(), uuid4(), uuid4()
    ctx = SimpleNamespace(user=SimpleNamespace(identity="ui"))
    bound = ThreadBinding(workspace, 1)

    async def metadata(requested):
        assert requested == thread
        return {"graph_schema_version": security.GRAPH_SCHEMA_VERSION}, bound

    async def validate(binding):
        assert binding == bound

    monkeypatch.setattr(security, "_bound_thread_metadata", metadata)
    monkeypatch.setattr(security, "_revalidate_binding", validate)
    value = {
        "thread_id": thread,
        "action": "interrupt",
        "metadata": {"run_ids": [run], "status": None},
    }
    assert await security.allow_thread_update(ctx, value) is False
    marker = security.RUN_CANCEL_CONTEXT.set((thread, run))
    try:
        assert await security.allow_thread_update(ctx, value) == binding_filter(bound)
        for patch in [
            {"action": "rollback"},
            {"metadata": {"run_ids": [uuid4()], "status": None}},
            {"metadata": {"run_ids": [run, run], "status": None}},
            {"metadata": {"run_ids": [run], "status": "running"}},
            {"thread_id": uuid4()},
        ]:
            assert await security.allow_thread_update(ctx, {**value, **patch}) is False
        assert await security.allow_thread_update(ctx, {"thread_id": thread}) is False
        assert (
            await security.allow_thread_update(
                SimpleNamespace(user=SimpleNamespace(identity="runtime")), value
            )
            is False
        )
    finally:
        security.RUN_CANCEL_CONTEXT.reset(marker)
    assert await security.allow_thread_update(ctx, value) is False


@pytest.mark.asyncio
async def test_cancel_request_marker_is_cleared_when_downstream_fails(monkeypatch):
    from uuid import uuid4

    from src.interfaces.langgraph.run_requests import RUN_CANCEL_CONTEXT

    thread, run = uuid4(), uuid4()
    monkeypatch.setenv('AGENT_SERVER_UI_TOKEN','isolated-ui-token')
    async def downstream(scope, receive, send):
        assert RUN_CANCEL_CONTEXT.get() == (thread, run)
        raise RuntimeError('controlled downstream failure')
    async def receive(): return {'type':'http.request','body':b'', 'more_body':False}
    async def send(message): pass
    scope = {'type':'http', 'method':'POST', 'path':f'/threads/{thread}/runs/{run}/cancel', 'query_string':b'wait=1&action=interrupt', 'headers':[(b'authorization',b'Bearer isolated-ui-token')]}
    with pytest.raises(RuntimeError, match='controlled downstream failure'):
        await RunRequestMiddleware(downstream)(scope, receive, send)
    assert RUN_CANCEL_CONTEXT.get() is None


@pytest.mark.parametrize("wait", [False, True])
def test_cancel_accepts_installed_sdk_empty_and_exact_json_null(monkeypatch, wait):
    from uuid import uuid4

    from langgraph_sdk.client import SyncLangGraphClient
    from src.interfaces.langgraph.run_requests import RUN_CANCEL_CONTEXT

    thread, run = uuid4(), uuid4()
    observed = []

    async def endpoint(request):
        observed.append((RUN_CANCEL_CONTEXT.get(), await request.body(), request.headers.get("content-length")))
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/threads/{thread}/runs/{run}/cancel", endpoint, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "isolated-ui-token")
    with TestClient(app, headers={"Authorization": "Bearer isolated-ui-token"}) as http:
        SyncLangGraphClient(http).runs.cancel(str(thread), str(run), wait=wait, action="interrupt")
    assert observed == [((thread, run), b"", "0")]
    assert RUN_CANCEL_CONTEXT.get() is None


@pytest.mark.parametrize("body", [
    b"{}", b"[]", b'""', b"true", b"false", b"0", b"1",
    b'{"state":{}}', b'{"config":{}}', b'{"update":{}}',
    b" null", b"null ", b"NULL", b"null\n", b"nul", b"nullnull",
])
def test_cancel_never_accepts_data_or_alternate_null_serializations(monkeypatch, body):
    from uuid import uuid4

    from src.interfaces.langgraph.run_requests import RUN_CANCEL_CONTEXT

    async def endpoint(request):
        raise AssertionError("untrusted cancellation body reached the server")

    app = Starlette(routes=[Route("/threads/{thread}/runs/{run}/cancel", endpoint, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "isolated-ui-token")
    with TestClient(app, headers={"Authorization": "Bearer isolated-ui-token"}) as http:
        result = http.post(f"/threads/{uuid4()}/runs/{uuid4()}/cancel?action=interrupt&wait=1",
            content=body, headers={"Content-Type": "application/json"})
    assert result.status_code == 403
    assert RUN_CANCEL_CONTEXT.get() is None


@pytest.mark.parametrize("headers", [
    {}, {"Content-Type": "text/plain"}, {"Content-Type": "application/json; charset=utf-8"},
    {"Content-Type": "application/json", "Content-Length": "3"},
    {"Content-Type": "application/json", "Content-Length": "5"},
])
def test_cancel_json_null_requires_the_installed_sdk_header_contract(monkeypatch, headers):
    from uuid import uuid4

    async def endpoint(request):
        raise AssertionError("unsupported null envelope reached the server")

    app = Starlette(routes=[Route("/threads/{thread}/runs/{run}/cancel", endpoint, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "isolated-ui-token")
    with TestClient(app, headers={"Authorization": "Bearer isolated-ui-token"}) as http:
        result = http.post(f"/threads/{uuid4()}/runs/{uuid4()}/cancel?wait=1",
            content=b"null", headers=headers)
    assert result.status_code == 403

@pytest.mark.parametrize("same", [True, False])
def test_protocol_context_thread_identity_is_verified(same):
    from uuid import uuid4
    from src.interfaces.langgraph.auth import _validated_runtime_context
    thread = uuid4()
    kwargs = {"context": {"thread_id": str(thread if same else uuid4()), "web_access_enabled": True}}
    if same:
        assert _validated_runtime_context(kwargs, thread).web_access_enabled is True
    else:
        with pytest.raises(ValueError, match="INVALID_RUNTIME_CONTEXT"):
            _validated_runtime_context(kwargs, thread)


def test_official_protocol_marker_is_not_user_runtime_context():
    from langgraph_api.event_streaming.constants import EVENT_STREAMING_V2_CONFIG_KEY
    from src.interfaces.langgraph.auth import _validated_runtime_context
    assert _validated_runtime_context({"context": {EVENT_STREAMING_V2_CONFIG_KEY: True}}).web_access_enabled is False


@pytest.mark.parametrize("value", [1, "true", None, {}])
def test_protocol_marker_requires_boolean(value):
    from langgraph_api.event_streaming.constants import EVENT_STREAMING_V2_CONFIG_KEY
    from src.interfaces.langgraph.auth import _validated_runtime_context
    with pytest.raises(ValueError, match="INVALID_RUNTIME_CONTEXT"):
        _validated_runtime_context({"context": {EVENT_STREAMING_V2_CONFIG_KEY: value}})


def test_official_edit_checkpoint_is_transport_not_runtime_context():
    from uuid import uuid4
    from src.interfaces.langgraph.auth import _validated_runtime_context
    checkpoint = str(uuid4())
    kwargs = {"context": {"checkpoint_id": checkpoint, "web_access_enabled": True},
              "config": {"configurable": {"checkpoint_id": checkpoint}}}
    assert _validated_runtime_context(kwargs).web_access_enabled is True


@pytest.mark.parametrize("context_value,config_value", [
    ("not-a-checkpoint", "not-a-checkpoint"), (None, None),
    ("00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000002"),
    ("00000000-0000-0000-0000-000000000001", None),
])
def test_context_cannot_forge_or_disagree_with_edit_checkpoint(context_value, config_value):
    from src.interfaces.langgraph.auth import _validated_runtime_context
    with pytest.raises(ValueError, match="INVALID_RUNTIME_CONTEXT"):
        _validated_runtime_context({"context": {"checkpoint_id": context_value},
                                    "config": {"configurable": {"checkpoint_id": config_value}}})
