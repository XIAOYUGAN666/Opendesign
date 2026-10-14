import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.security.run_requests import RunRequestMiddleware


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
