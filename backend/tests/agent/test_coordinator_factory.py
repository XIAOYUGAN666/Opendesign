from __future__ import annotations

from types import SimpleNamespace

from langchain_core.tools import tool

from app.agent.coordinator import (
    COORDINATOR_NAME,
    OpenDesignCoordinatorState,
    OpenDesignRunContext,
    build_opendesign_coordinator,
)


@tool
def sample_status_tool() -> str:
    """Return a sample status."""

    return "ok"


def test_coordinator_exports_public_contract() -> None:
    assert COORDINATOR_NAME == "opendesign-coordinator"
    assert callable(build_opendesign_coordinator)
    assert "__annotations__" in OpenDesignCoordinatorState.__dict__
    assert OpenDesignRunContext().user_id == "local-user"


def test_build_opendesign_coordinator_wires_schemas(
    monkeypatch,
    tmp_path,
) -> None:
    captured: dict[str, object] = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(name=kwargs["name"])

    built_model = object()
    monkeypatch.setattr(
        "app.agent.coordinator.factory.create_deep_agent",
        fake_create_deep_agent,
    )
    monkeypatch.setattr(
        "app.agent.coordinator.factory.build_model",
        lambda *_args, **_kwargs: built_model,
    )
    monkeypatch.setattr(
        "app.agent.coordinator.factory.mcp_runtime_service",
        lambda: SimpleNamespace(manifests={}),
    )
    settings = SimpleNamespace(
        default_model="mock:assistant",
        skills_dir=tmp_path / "skills",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
    )

    coordinator = build_opendesign_coordinator(
        settings=settings,
        checkpointer=object(),
        store=object(),
        thread_id="thread-a",
        base_tools=[sample_status_tool],
    )

    assert coordinator.name == COORDINATOR_NAME
    assert captured["name"] == COORDINATOR_NAME
    assert captured["model"] is built_model
    assert captured["state_schema"] is OpenDesignCoordinatorState
    assert captured["context_schema"] is OpenDesignRunContext
