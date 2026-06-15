from __future__ import annotations

from types import SimpleNamespace

import app.agent.coordinator.modeling as modeling
from app.agent.coordinator.context import OpenDesignRunContext


class RequestDouble:
    def __init__(self, context: object) -> None:
        self.runtime = SimpleNamespace(context=context)
        self.model = "base-model"

    def override(self, **updates: object) -> "RequestDouble":
        clone = RequestDouble(self.runtime.context)
        clone.model = updates.get("model", self.model)
        return clone


def test_configurable_model_uses_official_init_chat_model_for_runtime_context(
    monkeypatch,
) -> None:
    calls: list[str] = []

    def fake_init_chat_model(model_name: str):
        calls.append(model_name)
        return f"model:{model_name}"

    monkeypatch.setattr(modeling, "init_chat_model", fake_init_chat_model)

    result = modeling.configurable_model.wrap_model_call(
        RequestDouble(OpenDesignRunContext(model="openai:gpt-5.4")),
        lambda request: request.model,
    )

    assert result == "model:openai:gpt-5.4"
    assert calls == ["openai:gpt-5.4"]


def test_configurable_model_falls_back_to_default_model(monkeypatch) -> None:
    calls: list[str] = []

    def fake_init_chat_model(model_name: str):
        calls.append(model_name)
        return f"model:{model_name}"

    monkeypatch.setattr(modeling, "init_chat_model", fake_init_chat_model)
    monkeypatch.setattr(
        modeling,
        "SETTINGS",
        SimpleNamespace(default_model="openai:gpt-5.4-mini"),
    )

    result = modeling.configurable_model.wrap_model_call(
        RequestDouble(SimpleNamespace(model="")),
        lambda request: request.model,
    )

    assert result == "model:openai:gpt-5.4-mini"
    assert calls == ["openai:gpt-5.4-mini"]
