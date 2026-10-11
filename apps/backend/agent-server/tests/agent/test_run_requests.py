import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.security.run_requests import RunRequestMiddleware


async def echo(request: Request):
    return JSONResponse(await request.json())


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
