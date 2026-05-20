from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.agent import graph as agent_graph


def test_build_graph_invokes_explicit_langgraph_mock_agent(monkeypatch, tmp_path):
    monkeypatch.setattr(
        agent_graph,
        "SETTINGS",
        SimpleNamespace(
            default_model="mock:assistant",
            checkpoint_db_path=tmp_path / "checkpoints.sqlite",
            model_policy={
                "default_model": "mock:assistant",
                "complex_model": "mock:assistant",
                "fallback_models": ["mock:assistant"],
                "complexity": {"input_chars_threshold": 120},
            },
            model_retry_policy={
                "max_retries": 0,
                "initial_delay": 0,
                "backoff_factor": 1,
                "max_delay": 0,
            },
            model_auto_fallback=False,
        ),
    )

    graph = agent_graph._build_graph([])
    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="你好")]},
            {"configurable": {"thread_id": "test-thread"}},
        )
    )

    assert result["messages"][-1].content.startswith("这是 mock 模型响应")
