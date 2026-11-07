from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.infrastructure.config.settings import Settings


def configured(**extra):
    return Settings(
        _env_file=None,
        database_url="postgresql+psycopg://test:synthetic@127.0.0.1:5432/test",
        api_server_public_token="public-synthetic",
        api_server_tauri_token="tauri-synthetic",
        api_server_agent_token="agent-synthetic",
        api_server_allowed_origins="http://localhost:3000",
        **extra,
    )


def test_ingestion_uses_only_mineru_and_beijing_bailian_credentials():
    assert configured(
        mineru_token="synthetic-mineru", dashscope_api_key="synthetic-bailian"
    ).knowledge_ingestion_configured
    assert not configured(mineru_token="synthetic-mineru").knowledge_ingestion_configured
    assert not configured(dashscope_api_key="synthetic-bailian").knowledge_ingestion_configured


@pytest.mark.parametrize(
    "key",
    [
        "openai_api_key",
        "openrouter_api_key",
        "knowledge_openai_concurrency",
        "knowledge_openrouter_concurrency",
        "knowledge_qdrant_write_concurrency",
    ],
)
def test_retired_fields_are_rejected_without_echoing_input(key):
    with pytest.raises(ValidationError) as captured:
        configured(**{key: "retired-private-synthetic-marker"})
    assert "retired-private-synthetic-marker" not in str(captured.value)
