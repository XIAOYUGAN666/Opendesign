from __future__ import annotations

import contextlib
import os
from typing import TypedDict
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph_sdk import get_client
from langgraph_sdk.runtime import ServerRuntime

from phase0_admission import admission


PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
FACTORY_EVENTS_NAMESPACE = ("phase0", "factory-events")


class ContractState(TypedDict, total=False):
    probe: str
    observation: dict[str, object]


def build_contract_graph(observation: dict[str, object]):
    async def report(_: ContractState) -> ContractState:
        return {"observation": observation}

    builder = StateGraph(ContractState)
    builder.add_node("report", report)
    builder.add_edge(START, "report")
    builder.add_edge("report", END)
    return builder.compile()


@contextlib.asynccontextmanager
async def make_graph(config: RunnableConfig, runtime: ServerRuntime):
    configurable = config.get("configurable", {})
    thread_id = configurable.get("thread_id")
    ticket: str | None = None
    admission_revision: int | None = None
    if runtime.execution_runtime is not None:
        if not thread_id:
            raise RuntimeError("execution requires a thread identity")
        ticket = str(thread_id)
        admission_revision = await admission.admit(ticket)
        try:
            await admission.prepare(ticket)
        except BaseException:
            await admission.release(ticket)
            raise

    workspace_id = None
    try:
        if thread_id:
            async with get_client(
                url=os.environ["PHASE0_AGENT_SERVER_URL"],
                headers={
                    "authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]
                },
            ) as client:
                thread = await client.threads.get(str(thread_id))
            workspace_id = thread.get("metadata", {}).get("workspace_id")

        profile_item = await runtime.store.aget(PROFILE_NAMESPACE, PROFILE_KEY)
        observation = {
            "access_context": runtime.access_context,
            "has_execution_runtime": runtime.execution_runtime is not None,
            "thread_id": thread_id,
            "workspace_id": workspace_id,
            "profile": profile_item.value if profile_item else None,
            "admission_revision": admission_revision,
        }
        await runtime.store.aput(FACTORY_EVENTS_NAMESPACE, str(uuid4()), observation)
        yield build_contract_graph(observation)
    finally:
        if ticket is not None:
            await admission.release(ticket)
