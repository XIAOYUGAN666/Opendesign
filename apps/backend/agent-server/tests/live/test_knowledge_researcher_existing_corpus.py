"""Opt-in billable child probe against an already published disposable API corpus."""

from __future__ import annotations

import asyncio
import os
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

import pytest
from dotenv import dotenv_values
from langchain_core.messages import HumanMessage

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchResult,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
    SelectedScope,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_EXISTING_AGENT_LIVE") != "1",
    reason="explicit disposable-corpus and billable Luna probe only",
)


def _test_database_url(source: str, name: str) -> str:
    parsed = urlsplit(source)
    assert parsed.scheme == "postgresql+psycopg" and parsed.hostname == "127.0.0.1"
    assert name.startswith("api_server_test_") and name != parsed.path.removeprefix("/")
    return urlunsplit(
        (parsed.scheme, parsed.netloc, f"/{name}", parsed.query, parsed.fragment)
    )


def _wait_for_loopback(port: int, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        assert process.poll() is None, "test-owned API process did not start"
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.25)
    pytest.fail("test-owned API readiness timed out")


def test_published_handbook_answer_has_matching_source_and_pdf_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent_workspace = Path(__file__).resolve().parents[2]
    api_workspace = agent_workspace.parent / "api-server"
    api_values = dotenv_values(api_workspace / ".env")
    agent_values = dotenv_values(agent_workspace / ".env")
    assert api_values.get("DATABASE_URL")
    assert api_values.get("OPENAI_API_KEY") and api_values.get("OPENROUTER_API_KEY")
    assert agent_values.get("OPENAI_API_KEY")
    name = os.environ["KNOWLEDGE_AGENT_DIAGNOSTIC_DB_NAME"]
    database_url = _test_database_url(str(api_values["DATABASE_URL"]), name)
    data_dir = Path(os.environ["KNOWLEDGE_AGENT_DIAGNOSTIC_DATA_DIR"]).resolve()
    temp_root = Path(tempfile.gettempdir()).resolve()
    assert data_dir.parent == temp_root and data_dir.name.startswith(
        "opendesign-kb-native-"
    )
    assert (
        data_dir / "knowledge" / "provider-cache" / "fastembed" / "models--Qdrant--bm25"
    ).is_dir()
    assert (
        os.environ["KNOWLEDGE_AGENT_DIAGNOSTIC_QDRANT_URL"] == "http://127.0.0.1:6333"
    )
    assert os.getenv("HF_HUB_OFFLINE") == "1"
    base_id = UUID(os.environ["KNOWLEDGE_AGENT_DIAGNOSTIC_BASE_ID"])
    handbook_id = UUID(os.environ["KNOWLEDGE_AGENT_DIAGNOSTIC_DOCUMENT_ID"])
    port = 8017
    agent_token = token_urlsafe(32)
    api_env = os.environ.copy()
    api_env.update(
        {
            "DATABASE_URL": database_url,
            "API_SERVER_PUBLIC_TOKEN": token_urlsafe(32),
            "API_SERVER_TAURI_TOKEN": token_urlsafe(32),
            "API_SERVER_AGENT_TOKEN": agent_token,
            "API_SERVER_DATA_DIR": str(data_dir),
            "API_SERVER_ALLOWED_ORIGINS": "http://127.0.0.1:3000",
            "API_SERVER_ALLOWED_HOSTS": "127.0.0.1",
            "MINERU_TOKEN": str(api_values.get("MINERU_TOKEN") or ""),
            "OPENAI_API_KEY": str(api_values["OPENAI_API_KEY"]),
            "OPENROUTER_API_KEY": str(api_values["OPENROUTER_API_KEY"]),
            "QDRANT_URL": "http://127.0.0.1:6333",
            "HF_HUB_OFFLINE": "1",
            "LANGSMITH_TRACING": "false",
        }
    )
    api_python = api_workspace / ".venv" / "Scripts" / "python.exe"
    assert api_python.is_file()
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            [
                str(api_python),
                "-m",
                "uvicorn",
                "src.interfaces.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--loop",
                "src.infrastructure.app_factory:uvicorn_selector_event_loop_factory",
            ],
            cwd=api_workspace,
            env=api_env,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            _wait_for_loopback(port, process)
            monkeypatch.setenv("API_SERVER_URL", f"http://127.0.0.1:{port}")
            monkeypatch.setenv("API_SERVER_AGENT_TOKEN", agent_token)
            monkeypatch.setenv("LANGSMITH_TRACING", "false")
            child = create_knowledge_researcher(
                model_environment=ModelEnvironment(
                    openai_api_key=str(agent_values["OPENAI_API_KEY"]),
                    deepseek_api_key="",
                ),
                context=KnowledgeResearchContext(
                    scope=SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
                ),
            )
            state = asyncio.run(
                child["runnable"].ainvoke(
                    {
                        "messages": [
                            HumanMessage(
                                content="《胶合木设计手册（2025版）》中，胶合木构件在各种受力情况下，计算应根据哪项规范？请引用手册对应的 PDF 页码。"
                            )
                        ]
                    }
                )
            )
            result = state.get("structured_response")
            assert isinstance(result, KnowledgeResearchResult)
            assert result.status in {"success", "partial"}, (
                f"status={result.status} reason={result.termination_reason} "
                f"searches={result.attempts.logical_searches} "
                f"model_calls={result.attempts.model_calls}"
            )
            assert re.search(r"50708\s*[-–]\s*2012", result.answer)
            assert any(
                item.document_id == handbook_id
                and (
                    item.page_index == 23
                    or item.page_range is not None
                    and item.page_range[0] <= 23 <= item.page_range[1]
                )
                for item in result.evidence
            )
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
