from __future__ import annotations

import asyncio
import contextlib
from typing import TypedDict
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from langgraph_sdk.runtime import ServerRuntime


FACTORY_EVENTS_NAMESPACE = ("phase3", "factory-events")


class ProbeState(TypedDict, total=False):
    mode: str
    result: str


def _string_value(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _probe_identifiers(config: RunnableConfig) -> tuple[str | None, str | None]:
    configurable = config.get("configurable", {})
    if not isinstance(configurable, dict):
        return None, None
    return (
        _string_value(configurable.get("thread_id")),
        _string_value(configurable.get("run_id")),
    )


def _build_graph() -> object:
    async def execute(state: ProbeState) -> ProbeState:
        mode = state.get("mode", "normal")
        if mode == "error":
            raise RuntimeError("phase3 factory probe error")
        if mode == "interrupt":
            interrupt({"kind": "phase3_factory_probe"})
        if mode == "wait":
            await asyncio.sleep(60)
        return {"result": mode}

    builder = StateGraph(ProbeState)
    builder.add_node("execute", execute)
    builder.add_edge(START, "execute")
    builder.add_edge("execute", END)
    return builder.compile()


@contextlib.asynccontextmanager
async def make_graph(config: RunnableConfig, runtime: ServerRuntime):
    thread_id, public_run_id = _probe_identifiers(config)
    resource_entered = runtime.execution_runtime is not None
    event_key = str(uuid4())
    event = {
        "access_context": runtime.access_context,
        "thread_id": thread_id,
        "public_run_id": public_run_id,
        "lease_resolution_identity": thread_id,
        "has_execution_runtime": resource_entered,
        "resource_entered": resource_entered,
        "resource_exited": False,
        "resource_enter_count": 1 if resource_entered else 0,
        "resource_exit_count": 0,
        "store_via_runtime": True,
    }
    await runtime.store.aput(FACTORY_EVENTS_NAMESPACE, event_key, event)
    try:
        yield _build_graph()
    finally:
        if resource_entered:
            event["resource_exited"] = True
            event["resource_exit_count"] = 1
            await runtime.store.aput(FACTORY_EVENTS_NAMESPACE, event_key, event)
