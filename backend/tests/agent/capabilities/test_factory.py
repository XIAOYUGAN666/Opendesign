from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.tools import tool

from app.agent.capabilities.factory import build_capability_catalog
from app.platform.config import AppSettings


@tool
def search_knowledge(query: str) -> str:
    """Search the OpenDesign knowledge base."""

    return query


@pytest.mark.asyncio
async def test_build_capability_catalog_registers_builtin_mcp_groups(
    monkeypatch,
    tmp_path,
):
    async def fake_load_mcp_tools(settings):
        return []

    settings = AppSettings(
        default_model="openai:gpt-5.4-mini",
        checkpoint_db_path=tmp_path / "checkpoints.sqlite",
        memory_store_db_path=tmp_path / "memory.sqlite",
        admin_db_path=tmp_path / "admin.sqlite",
        knowledge_storage_root=tmp_path / "knowledge-files",
        knowledge_vectorstore_path=tmp_path / "knowledge-vector",
        knowledge_embedding_model="mock-embedding",
        mcp_servers={},
        mcp_config_path=tmp_path / "mcp.json",
        skills_dir=tmp_path / "skills",
    )
    runtime_service = SimpleNamespace()

    monkeypatch.setattr(
        "app.agent.capabilities.factory.load_mcp_tools",
        fake_load_mcp_tools,
        raising=False,
    )
    monkeypatch.setattr("app.agent.capabilities.factory.build_web_search_tools", lambda: [])
    monkeypatch.setattr(
        "app.agent.capabilities.factory.build_knowledge_search_tool",
        lambda service: search_knowledge,
    )
    monkeypatch.setattr(
        "app.agent.capabilities.factory.mcp_runtime_service",
        lambda: runtime_service,
    )

    catalog = await build_capability_catalog(settings)

    descriptor_names = set(catalog.descriptors_by_name())
    assert catalog.tools
    assert {"mcp_list_servers", "mcp_list_connectors"}.intersection(descriptor_names)


@pytest.mark.asyncio
async def test_build_capability_catalog_defers_runtime_mcp_tool_loading(
    monkeypatch,
    tmp_path,
):
    async def fail_if_runtime_tools_are_loaded(settings):  # noqa: ANN001 - test double.
        raise AssertionError("runtime MCP tools must be loaded by run-scoped middleware")

    settings = AppSettings(
        default_model="openai:gpt-5.4-mini",
        checkpoint_db_path=tmp_path / "checkpoints.sqlite",
        memory_store_db_path=tmp_path / "memory.sqlite",
        admin_db_path=tmp_path / "admin.sqlite",
        knowledge_storage_root=tmp_path / "knowledge-files",
        knowledge_vectorstore_path=tmp_path / "knowledge-vector",
        knowledge_embedding_model="mock-embedding",
        mcp_servers={"rfem": {"transport": "stdio", "enabled": True}},
        mcp_config_path=tmp_path / "mcp.json",
        skills_dir=tmp_path / "skills",
    )
    runtime_service = SimpleNamespace()

    monkeypatch.setattr(
        "app.agent.capabilities.factory.load_mcp_tools",
        fail_if_runtime_tools_are_loaded,
        raising=False,
    )
    monkeypatch.setattr("app.agent.capabilities.factory.build_web_search_tools", lambda: [])
    monkeypatch.setattr(
        "app.agent.capabilities.factory.build_knowledge_search_tool",
        lambda service: search_knowledge,
    )
    monkeypatch.setattr(
        "app.agent.capabilities.factory.mcp_runtime_service",
        lambda: runtime_service,
    )

    catalog = await build_capability_catalog(settings)

    descriptor_names = set(catalog.descriptors_by_name())
    assert "mcp_list_connectors" in descriptor_names
    assert "search_knowledge" in descriptor_names
