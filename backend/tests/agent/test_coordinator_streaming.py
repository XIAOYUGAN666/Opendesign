from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.store.memory import InMemoryStore

from app.agent.coordinator import build_opendesign_coordinator
from app.agent.coordinator.context import OpenDesignRunContext


class BindableFakeChatModel(FakeListChatModel):
    def bind_tools(self, tools, **kwargs):  # noqa: ANN001 - LangChain test double signature.
        return self


def test_event_streaming_uses_official_deep_agent_state_shape() -> None:
    from app.agent.coordinator.state import OpenDesignCoordinatorState

    annotations = OpenDesignCoordinatorState.__annotations__
    assert "todos" not in annotations
    assert "web_search_enabled" not in annotations
    assert "dlubal_knowledge_enabled" not in annotations
    assert "mcp_snapshot" in annotations


def test_compiled_deep_agent_streams_official_messages_and_values(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.agent.coordinator.modeling.init_chat_model",
        lambda *_args, **_kwargs: BindableFakeChatModel(responses=["ok"]),
    )

    async def collect_stream_types() -> set[str]:
        settings = SimpleNamespace(
            default_model=BindableFakeChatModel(responses=["ok"]),
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "attachments",
            skills_dir=tmp_path / "skills",
        )
        graph = build_opendesign_coordinator(
            settings=settings,
            checkpointer=None,
            store=InMemoryStore(),
            thread_id="event-streaming-test",
            base_tools=[],
        )
        stream_types: set[str] = set()
        async for chunk in graph.astream(
            {"messages": [{"role": "user", "content": "event-stream-ok"}]},
            {"configurable": {"thread_id": "event-streaming-test"}},
            context=OpenDesignRunContext(model="openai:gpt-5.4-mini"),
            stream_mode=["messages", "values"],
            version="v2",
        ):
            stream_types.add(str(chunk["type"]))
        return stream_types

    assert {"messages", "values"}.issubset(asyncio.run(collect_stream_types()))


def test_compiled_deep_agent_stream_values_include_mcp_snapshot(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        "app.agent.coordinator.modeling.init_chat_model",
        lambda *_args, **_kwargs: BindableFakeChatModel(responses=["ok"]),
    )

    async def collect_snapshots() -> list[dict[str, object]]:
        settings = SimpleNamespace(
            default_model=BindableFakeChatModel(responses=["ok"]),
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "attachments",
            skills_dir=tmp_path / "skills",
        )
        graph = build_opendesign_coordinator(
            settings=settings,
            checkpointer=None,
            store=InMemoryStore(),
            thread_id="event-streaming-snapshot-test",
            base_tools=[],
        )
        snapshots: list[dict[str, object]] = []
        async for chunk in graph.astream(
            {"messages": [{"role": "user", "content": "event-stream-snapshot"}]},
            {"configurable": {"thread_id": "event-streaming-snapshot-test"}},
            context=OpenDesignRunContext(
                model="openai:gpt-5.4-mini",
                enabled_mcp_servers=("rfem",),
                enabled_tool_groups=("rfem.read",),
            ),
            stream_mode=["values"],
            version="v2",
        ):
            if str(chunk.get("type")) != "values":
                continue
            data = chunk.get("data")
            if not isinstance(data, dict):
                continue
            snapshot = data.get("mcp_snapshot")
            if isinstance(snapshot, dict):
                snapshots.append(snapshot)
        return snapshots

    assert {
        "enabled_mcp_servers": ["rfem"],
        "enabled_tool_groups": ["rfem.read"],
    } in asyncio.run(collect_snapshots())
