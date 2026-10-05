from __future__ import annotations

import ast
from pathlib import Path
from uuid import uuid4

from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)


AGENT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = AGENT_ROOT / "tests" / "fixtures"


def test_locked_thread_metadata_contract_is_preserved_by_public_sdk(
    tmp_path: Path,
) -> None:
    application = stage_fixture_application(
        tmp_path / "application",
        fixture_root=FIXTURE_ROOT,
        fixture_names=("deterministic_chat_agent.py",),
        config_name="langgraph.json",
    )

    workspace_id = str(uuid4())
    thread_id = str(uuid4())
    original_metadata = {
        "workspace_id": workspace_id,
        "workspace_binding_version": 1,
        "archived": False,
        "title": "原始标题",
    }

    with running_agent_server(
        application,
        workspace_root=AGENT_ROOT,
    ) as server:
        client = get_sync_client(url=server.url)

        created = client.threads.create(
            thread_id=thread_id,
            graph_id="agent",
            metadata=original_metadata,
        )

        assert created["thread_id"] == thread_id
        assert created["metadata"] == {
            **original_metadata,
            "graph_id": "agent",
        }

        retried = client.threads.create(
            thread_id=thread_id,
            graph_id="agent",
            if_exists="do_nothing",
            metadata={
                "workspace_id": str(uuid4()),
                "workspace_binding_version": 99,
                "archived": True,
                "title": "冲突重试标题",
            },
        )
        assert retried["thread_id"] == thread_id
        assert retried["metadata"] == created["metadata"]

        renamed = client.threads.update(
            thread_id,
            metadata={"title": "更新后的标题"},
        )
        assert renamed is not None
        assert renamed["metadata"] == {
            **original_metadata,
            "graph_id": "agent",
            "title": "更新后的标题",
        }

        archived = client.threads.update(thread_id, metadata={"archived": True})
        assert archived is not None
        assert archived["metadata"] == {
            **original_metadata,
            "graph_id": "agent",
            "title": "更新后的标题",
            "archived": True,
        }

        fetched = client.threads.get(thread_id)
        assert fetched["metadata"] == archived["metadata"]

        by_graph_id = client.threads.search(
            metadata={"graph_id": "agent"},
            ids=[thread_id],
        )
        assert [row["thread_id"] for row in by_graph_id] == [thread_id]

        by_workspace_id = client.threads.search(
            metadata={"workspace_id": workspace_id},
        )
        assert [row["thread_id"] for row in by_workspace_id] == [thread_id]


def test_phase2_production_sources_do_not_import_langgraph_private_api() -> None:
    sources = [path for path in (AGENT_ROOT / "app").rglob("*.py") if path.is_file()]

    assert sources
    for path in sources:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imports = (
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in (
                node.names
                if isinstance(node, ast.Import)
                else [ast.alias(name=node.module or "")]
            )
        )
        assert all(
            name != "langgraph_api" and not name.startswith("langgraph_api.")
            for name in imports
        ), path
