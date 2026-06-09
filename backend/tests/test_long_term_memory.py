from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from app.agent.runtime.memory import (
    consolidate_long_term_memory,
    load_long_term_memory,
    save_long_term_memory,
)


class FakeStoreItem:
    def __init__(self, key: str, value: dict[str, Any]) -> None:
        self.key = key
        self.value = value


class FakeAsyncStore:
    def __init__(self) -> None:
        self.values: dict[tuple[str, ...], dict[str, dict[str, Any]]] = {}
        self.put_calls: list[tuple[tuple[str, ...], str, dict[str, Any]]] = []

    async def aput(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
    ) -> None:
        self.values.setdefault(namespace, {})[key] = value
        self.put_calls.append((namespace, key, value))

    async def asearch(
        self,
        namespace: tuple[str, ...],
        **_: Any,
    ) -> list[FakeStoreItem]:
        return [
            FakeStoreItem(key, value)
            for key, value in self.values.get(namespace, {}).items()
        ]

    async def adelete(self, namespace: tuple[str, ...], key: str) -> None:
        self.values.get(namespace, {}).pop(key, None)


def _runtime(store: FakeAsyncStore) -> SimpleNamespace:
    return SimpleNamespace(
        context={"user_id": "designer-1"},
        execution_info=SimpleNamespace(thread_id="thread-1"),
        store=store,
    )


def test_save_long_term_memory_extracts_explicit_user_preference() -> None:
    async def run() -> FakeAsyncStore:
        store = FakeAsyncStore()
        await save_long_term_memory(
            _runtime(store),
            messages=[
                HumanMessage(
                    content="请记住：我以后偏好用单引号写 Python 字符串。"
                )
            ],
            response=AIMessage(content="已记住。"),
        )
        return store

    store = asyncio.run(run())

    assert len(store.put_calls) == 1
    _, key, value = store.put_calls[0]
    assert key == "user-preference-python-single-quotes"
    assert value["type"] == "user"
    assert "单引号" in value["description"]
    assert "Python" in value["body"]


def test_save_long_term_memory_does_not_store_ordinary_qa() -> None:
    async def run() -> FakeAsyncStore:
        store = FakeAsyncStore()
        await save_long_term_memory(
            _runtime(store),
            messages=[HumanMessage(content="解释一下 RFEM 节点荷载。")],
            response=AIMessage(content="RFEM 节点荷载用于把力施加到节点。"),
        )
        return store

    store = asyncio.run(run())

    assert store.put_calls == []


def test_save_long_term_memory_skips_tool_call_turns() -> None:
    async def run() -> FakeAsyncStore:
        store = FakeAsyncStore()
        await save_long_term_memory(
            _runtime(store),
            messages=[HumanMessage(content="记住：RFEM 修改前都要先确认。")],
            response=AIMessage(
                content="我先检查工具。",
                tool_calls=[
                    {
                        "name": "mcp__docs__get_model",
                        "args": {},
                        "id": "tool-call-1",
                    }
                ],
            ),
        )
        return store

    store = asyncio.run(run())

    assert store.put_calls == []


def test_load_long_term_memory_selects_relevant_records() -> None:
    async def run() -> str:
        store = FakeAsyncStore()
        runtime = _runtime(store)
        namespace = ("opendesign", "memories", "designer-1")
        await store.aput(
            namespace,
            "user-preference-tabs",
            {
                "name": "user-preference-tabs",
                "type": "user",
                "description": "用户偏好 tabs 缩进",
                "body": "写代码时优先使用 tabs 缩进。",
            },
        )
        await store.aput(
            namespace,
            "project-rfem-units",
            {
                "name": "project-rfem-units",
                "type": "project",
                "description": "RFEM 模型默认单位",
                "body": "RFEM 项目默认使用 kN 和 m。",
            },
        )

        return await load_long_term_memory(
            runtime,
            messages=[HumanMessage(content="创建 Python 文件时请注意缩进风格。")],
        )

    memory_context = asyncio.run(run())

    assert "user-preference-tabs" in memory_context
    assert "tabs 缩进" in memory_context
    assert "project-rfem-units" not in memory_context
    assert "kN" not in memory_context


def test_save_long_term_memory_upserts_duplicate_preference_by_name() -> None:
    async def run() -> FakeAsyncStore:
        store = FakeAsyncStore()
        runtime = _runtime(store)
        await save_long_term_memory(
            runtime,
            messages=[HumanMessage(content="记住：我偏好用单引号写 Python 字符串。")],
            response=AIMessage(content="已记住。"),
        )
        await save_long_term_memory(
            runtime,
            messages=[HumanMessage(content="记住：我还是偏好单引号，不要双引号。")],
            response=AIMessage(content="已更新。"),
        )
        return store

    store = asyncio.run(run())
    namespace = ("opendesign", "memories", "designer-1")

    assert list(store.values[namespace]) == ["user-preference-python-single-quotes"]
    assert len(store.put_calls) == 2


def test_consolidate_long_term_memory_prefers_user_memory_when_pruning() -> None:
    async def run() -> FakeAsyncStore:
        store = FakeAsyncStore()
        runtime = _runtime(store)
        namespace = ("opendesign", "memories", "designer-1")
        await store.aput(
            namespace,
            "project-old-fact",
            {
                "name": "project-old-fact",
                "type": "project",
                "description": "旧项目事实",
                "body": "较早的项目事实。",
                "updated_at": "2026-01-01T00:00:00+00:00",
            },
        )
        await store.aput(
            namespace,
            "feedback-latest",
            {
                "name": "feedback-latest",
                "type": "feedback",
                "description": "最新反馈",
                "body": "最新的工作方式反馈。",
                "updated_at": "2026-06-03T00:00:00+00:00",
            },
        )
        await store.aput(
            namespace,
            "user-preference-old",
            {
                "name": "user-preference-old",
                "type": "user",
                "description": "旧用户偏好",
                "body": "即使较早，也应优先保留用户偏好。",
                "updated_at": "2026-01-02T00:00:00+00:00",
            },
        )

        deleted = await consolidate_long_term_memory(runtime, max_records=2)
        assert deleted == 1
        return store

    store = asyncio.run(run())
    namespace = ("opendesign", "memories", "designer-1")

    assert set(store.values[namespace]) == {"feedback-latest", "user-preference-old"}
