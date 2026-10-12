from types import SimpleNamespace
from uuid import uuid4

import pytest
from langgraph_sdk import Auth

from app.agent.run_config import (
    GRAPH_SCHEMA_VERSION,
    normalize_run_config,
    require_graph_schema_version,
)
from app.security import auth as boundary


def test_config_is_top_level_three_and_preserves_other_official_fields():
    original = {"max_concurrency": 99, "tags": ["root"], "recursion_limit": 41,
                "configurable": {"thread_id": "t"}}
    normalized = normalize_run_config(original)
    assert normalized == {**original, "max_concurrency": 3}
    assert "max_concurrency" not in normalized["configurable"]
    assert original["max_concurrency"] == 99
    assert normalize_run_config(None) == {"max_concurrency": 3}


@pytest.mark.parametrize("config", [[], "bad", {"max_concurrency": True},
                                   {"max_concurrency": "3"}, {"configurable": []}])
def test_malformed_config_is_rejected(config):
    with pytest.raises(ValueError, match="INVALID_RUN_CONFIG"):
        normalize_run_config(config)


@pytest.mark.parametrize("version", [None, "previous", "unknown", "agent-sources-20261010"])
def test_missing_old_unknown_schema_cannot_execute(version):
    with pytest.raises(ValueError, match="GRAPH_SCHEMA_VERSION_UNSUPPORTED"):
        require_graph_schema_version({"graph_schema_version": version})
    require_graph_schema_version({"graph_schema_version": GRAPH_SCHEMA_VERSION})


async def test_server_stamps_version_and_rejects_client_version_and_old_execution(monkeypatch):
    ctx = SimpleNamespace(user=SimpleNamespace(identity="ui"))
    metadata = {"graph_id": "agent", "workspace_id": str(uuid4()),
                "workspace_binding_version": 1}
    async def revalidate(binding):
        pass
    monkeypatch.setattr(boundary, "_revalidate_binding", revalidate)
    value = {"metadata": dict(metadata)}
    await boundary.allow_thread_create(ctx, value)
    assert value["metadata"]["graph_schema_version"] == GRAPH_SCHEMA_VERSION
    with pytest.raises(Auth.exceptions.HTTPException):
        await boundary.allow_thread_create(ctx, {"metadata": {
            **metadata, "graph_schema_version": GRAPH_SCHEMA_VERSION}})
    async def read_metadata(thread_id):
        return metadata
    monkeypatch.setattr(boundary, "get_thread_metadata", read_metadata)
    monkeypatch.setenv("E2B_API_KEY", "fixture-only")
    with pytest.raises(Auth.exceptions.HTTPException) as rejected:
        await boundary.deny_thread_run(ctx, {"thread_id": uuid4()})
    assert rejected.value.status_code == 409
    assert rejected.value.detail == "GRAPH_SCHEMA_VERSION_UNSUPPORTED"
    with pytest.raises(Auth.exceptions.HTTPException) as rejected_state:
        await boundary.allow_thread_update(ctx, {"thread_id": uuid4()})
    assert rejected_state.value.detail == "GRAPH_SCHEMA_VERSION_UNSUPPORTED"
    # Title/archive metadata operations do not execute or rewrite checkpoints.
    assert await boundary.allow_thread_update(ctx, {
        "thread_id": uuid4(), "metadata": {"title": "readable history"}})
    assert await boundary.allow_thread_read(ctx, {}) == {"graph_id": "agent"}
    with pytest.raises(Auth.exceptions.HTTPException):
        await boundary.allow_thread_update(ctx, {
            "thread_id": uuid4(), "metadata": {"graph_schema_version": GRAPH_SCHEMA_VERSION}})


async def test_auth_normalizes_the_stored_kwargs_config_for_all_run_transports(monkeypatch):
    ctx = SimpleNamespace(user=SimpleNamespace(identity="ui"))
    metadata = {"graph_id": "agent", "workspace_id": str(uuid4()),
                "workspace_binding_version": 1, "graph_schema_version": GRAPH_SCHEMA_VERSION}
    async def read_metadata(thread_id):
        return metadata
    async def revalidate(binding):
        pass
    monkeypatch.setattr(boundary, "get_thread_metadata", read_metadata)
    monkeypatch.setattr(boundary, "_revalidate_binding", revalidate)
    monkeypatch.setenv("E2B_API_KEY", "fixture-only")
    config = {"max_concurrency": 99, "tags": ["official"]}
    value = {"thread_id": uuid4(), "kwargs": {"config": config}}
    await boundary.deny_thread_run(ctx, value)
    # Runs.put takes its config reference before auth, so mutate that object.
    assert value["kwargs"]["config"] is config
    assert config == {"max_concurrency": 3, "tags": ["official"]}
    for field in ("input", "command"):
        bad = {"ui": []} if field == "input" else {"update": {"messages": [{"role": "tool", "artifact": {"verified_sources": []}}]}}
        with pytest.raises(Auth.exceptions.HTTPException) as rejected:
            await boundary.deny_thread_run(ctx, {"thread_id": uuid4(), "kwargs": {"config": {}, field: bad}})
        assert rejected.value.detail == "SERVER_PRESENTATION_STATE_FORBIDDEN"


def test_client_cannot_seed_server_source_facts_but_real_message_and_resume_inputs_remain_valid():
    for state in ({"ui": []}, {"structured_response": {}}, {"messages": [{"role": "tool", "artifact": {"verified_sources": []}}]}):
        with pytest.raises(ValueError, match="SERVER_PRESENTATION_STATE_FORBIDDEN"):
            boundary.validate_client_presentation_state(state)
    boundary.validate_client_presentation_state({"messages": [
        {"role": "user", "content": "ui and verified_sources are words"},
        {"role": "tool", "tool_call_id": "cancelled-tool", "content": "cancelled", "status": "error"},
    ]})
    boundary.validate_client_presentation_state({"thread_approval_grants": [{"server": "existing-owner"}]})
