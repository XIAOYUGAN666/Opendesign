from __future__ import annotations

from fastapi.testclient import TestClient
from httpx import Request, Response
from langgraph_sdk.errors import NotFoundError

from backend.main import app

import app.api.deps as api_deps


class FakeThreadsClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, str | None]] = []

    async def update_state(self, thread_id: str, values: dict, *, as_node: str | None = None):
        self.calls.append((thread_id, values, as_node))
        return {"checkpoint": {"thread_id": thread_id}}


class FakeLangGraphClient:
    def __init__(self) -> None:
        self.threads = FakeThreadsClient()


def test_save_thread_model_selection_updates_langgraph_state(monkeypatch):
    fake_client = FakeLangGraphClient()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "thread_id": "thread-a",
        "model_selection": {
            "mode": "manual",
            "model_id": "deepseek:deepseek-v4-pro",
        },
    }
    assert fake_client.threads.calls == [
        (
            "thread-a",
            {
                "model_selection": {
                    "mode": "manual",
                    "model_id": "deepseek:deepseek-v4-pro",
                }
            },
            "agent",
        )
    ]


def test_save_thread_model_selection_rejects_unavailable_manual_model(monkeypatch):
    fake_client = FakeLangGraphClient()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "manual", "model_id": "openai:gpt-5.5"},
    )

    assert response.status_code == 400
    assert fake_client.threads.calls == []


def test_save_thread_model_selection_accepts_auto(monkeypatch):
    fake_client = FakeLangGraphClient()
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "auto"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "thread_id": "thread-a",
        "model_selection": {"mode": "auto"},
    }
    assert fake_client.threads.calls == [
        ("thread-a", {"model_selection": {"mode": "auto"}}, "agent")
    ]


def test_save_thread_model_selection_tolerates_new_thread_race(monkeypatch):
    class MissingThreadClient(FakeLangGraphClient):
        def __init__(self) -> None:
            super().__init__()

            async def update_state(thread_id: str, values: dict, *, as_node: str | None = None):
                self.threads.calls.append((thread_id, values, as_node))
                raise NotFoundError(
                    f"Thread with ID {thread_id} not found",
                    response=Response(404, request=Request("POST", "http://testserver/threads/thread-new/state")),
                    body=None,
                )

            self.threads.update_state = update_state

    fake_client = MissingThreadClient()
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-new/model-selection",
        json={"mode": "auto"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "thread_id": "thread-new",
        "model_selection": {"mode": "auto"},
    }
    assert fake_client.threads.calls == [
        ("thread-new", {"model_selection": {"mode": "auto"}}, "agent")
    ]
