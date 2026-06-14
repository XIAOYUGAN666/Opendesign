from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.tools import tool

from app.capabilities.factory import build_capability_catalog
from app.runtime.config import AppSettings


@tool
def search_dlubal_knowledge(query: str) -> str:
    """Search the Dlubal knowledge base."""

    return query


@pytest.mark.asyncio
async def test_build_capability_catalog_registers_builtin_mcp_groups(
    monkeypatch,
    tmp_path,
):
    async def fake_load_mcp_tools(settings):
        return []

    settings = AppSettings(
        default_model="mock:assistant",
        checkpoint_db_path=tmp_path / "checkpoints.sqlite",
        memory_store_db_path=tmp_path / "memory.sqlite",
        admin_db_path=tmp_path / "admin.sqlite",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        dlubal_knowledge_root=tmp_path / "knowledge",
        dlubal_vectorstore_path=tmp_path / "vectorstore",
        embedding_model="mock-embedding",
        mcp_servers={},
        mcp_config_path=tmp_path / "mcp.json",
        model_policy={},
        model_retry_policy={},
        model_auto_fallback=False,
        context_policy={},
        skills_dir=tmp_path / "skills",
    )
    runtime_service = SimpleNamespace()

    monkeypatch.setattr("app.capabilities.factory.load_mcp_tools", fake_load_mcp_tools)
    monkeypatch.setattr("app.capabilities.factory.build_web_search_tools", lambda: [])
    monkeypatch.setattr(
        "app.capabilities.factory.build_dlubal_knowledge_tool",
        lambda settings: search_dlubal_knowledge,
    )
    monkeypatch.setattr("app.capabilities.factory.build_attachment_tools", lambda **kwargs: [])
    monkeypatch.setattr("app.capabilities.factory.AttachmentStore", lambda path: object())
    monkeypatch.setattr(
        "app.capabilities.factory.mcp_runtime_service",
        lambda: runtime_service,
    )

    catalog = await build_capability_catalog(settings)

    descriptor_names = set(catalog.descriptors_by_name())
    assert catalog.tools
    assert {"mcp_list_servers", "mcp_list_connectors"}.intersection(descriptor_names)
