"""P01's isolated server application: official Auth, factory, agent and MCP.

The tiny scope table is a TEST adapter for interfaces to implement in T19/T20.
No product imports, engineering software, credentials, or process supervisor.
"""

from __future__ import annotations

import asyncio
import os
from contextlib import AsyncExitStack, asynccontextmanager
from copy import deepcopy
from secrets import compare_digest
from uuid import uuid4

from fastmcp import Client, FastMCP
from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    HumanInTheLoopMiddleware,
)
from langchain.mcp import MCPAdapter
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from langgraph_sdk import Auth, get_client
from langgraph_sdk.runtime import ServerRuntime
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

auth = Auth()
lock = asyncio.Lock()
configuration = {"ordinary": {"units": "mm"}, "revision": 1, "enabled": True}
scopes: dict[str, dict] = {}
admissions: list[dict] = []
factory_events: list[dict] = []
dispatches: list[dict] = []
reached: dict[str, asyncio.Event] = {}
continue_events: dict[str, asyncio.Event] = {}
finished: dict[str, asyncio.Event] = {}
maintenance = False
resource_revision = 1
desired_resource_revision = 1
old_resource_stopped = False
released_candidates: list[str] = []
mcp_connection_count = 0
inspection_topologies: list[dict] = []


def reference_count() -> int:
    return sum(scope["snapshot"]["has_disabled_plugin"] for scope in scopes.values())


async def release(reference: str) -> None:
    global resource_revision, old_resource_stopped
    async with lock:
        scopes.pop(reference, None)
        if not reference_count() and resource_revision != desired_resource_revision:
            old_resource_stopped = True
            resource_revision = desired_resource_revision


@auth.authenticate
async def authenticate(authorization: str | None = None):
    supplied = (authorization or "").removeprefix("Bearer ")
    if compare_digest(supplied, os.environ["PHASE0_UI_TOKEN"]):
        return {"identity": "probe", "permissions": ["probe"]}
    raise Auth.exceptions.HTTPException(status_code=401, detail="Unauthorized")


@auth.on
async def allow_fixture_routes(ctx, value):
    return True  # Only this test-owned process, never the product Auth policy.


@auth.on.threads.create_run
async def admit(ctx, value):
    thread = str(value["thread_id"])
    kwargs = value["kwargs"]
    config = kwargs.setdefault("config", {})
    configurable = config.setdefault("configurable", {})
    if "probe_scope_ref" in configurable:
        raise Auth.exceptions.HTTPException(status_code=422, detail="reservedField")
    is_resume = bool((kwargs.get("command") or {}).get("resume"))
    async with lock:
        if maintenance:
            raise Auth.exceptions.HTTPException(status_code=409, detail="maintenance")
        if is_resume:
            held = [
                (key, s)
                for key, s in scopes.items()
                if s["thread"] == thread and s["paused"]
            ]
            if len(held) != 1:
                raise Auth.exceptions.HTTPException(
                    status_code=409, detail="scopeUnavailable"
                )
            reference, scope = held[0]
        else:
            if (
                configuration["enabled"]
                and resource_revision != desired_resource_revision
            ):
                raise Auth.exceptions.HTTPException(
                    status_code=409, detail="resourceNotReady"
                )
            reference = str(uuid4())
            scope = {
                "thread": thread,
                "paused": False,
                "entered": False,
                "mode": (kwargs.get("input") or {}).get("mode", "normal"),
                "snapshot": {
                    "logical_run_id": reference,
                    "ordinary_configuration": deepcopy(configuration["ordinary"]),
                    "configuration_revision": configuration["revision"],
                    "has_disabled_plugin": configuration["enabled"],
                },
            }
            scopes[reference] = scope
        # Mutate the existing config reference retained by official Runs.put.
        configurable["probe_scope_ref"] = reference
        value["metadata"]["probe_scope_ref"] = reference
        admissions.append(
            {
                "reference": reference,
                "thread": thread,
                "snapshot": deepcopy(scope["snapshot"]),
                "resume": is_resume,
            }
        )
    return True


mcp = FastMCP("snapshot-fixture")


@mcp.tool
def unit_probe(units: str) -> dict:
    """Record a synthetic engineering-free invocation."""
    dispatches.append({"units": units})
    return {"units": units}


def local_echo(value: str) -> str:
    """Engineering-free base tool keeps the official agent topology stable."""
    return value


def topology(graph):
    diagram = graph.get_graph()
    return {
        "nodes": sorted(diagram.nodes),
        "edges": sorted(
            (edge.source, edge.target, edge.conditional) for edge in diagram.edges
        ),
    }


class ProbeState(AgentState):
    mode: str
    observation: dict


class ProbeModel(FakeMessagesListChatModel):
    tool_name: str | None = None
    units: str = "mm"

    def bind_tools(self, tools, **kwargs):
        return self

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.tool_name and not isinstance(messages[-1], ToolMessage):
            message = AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": str(uuid4()),
                        "name": self.tool_name,
                        "args": {"units": self.units},
                    }
                ],
            )
        else:
            message = AIMessage(content="done")
        return ChatResult(generations=[ChatGeneration(message=message)])


class SnapshotMiddleware(AgentMiddleware):
    state_schema = ProbeState

    def __init__(self, observation: dict, mode: str):
        self.observation = observation
        self.mode = mode

    async def abefore_agent(self, state, runtime):
        return {"observation": deepcopy(self.observation), "mode": self.mode}

    async def abefore_model(self, state, runtime):
        thread = self.observation["thread_id"]
        if self.mode == "error":
            raise RuntimeError("expected test-only failure")
        if self.mode == "wait":
            reached.setdefault(thread, asyncio.Event()).set()
            await continue_events.setdefault(thread, asyncio.Event()).wait()


@asynccontextmanager
async def make_graph(config: RunnableConfig, runtime: ServerRuntime):
    global mcp_connection_count
    if runtime.execution_runtime is None:
        graph = build_graph({}, "normal", [])
        inspection_topologies.append(topology(graph))
        yield graph
        return
    cfg = config["configurable"]
    reference = cfg["probe_scope_ref"]
    scope = scopes[reference]
    scope["entered"] = True
    scope["paused"] = False
    observation = {
        **deepcopy(scope["snapshot"]),
        "physical_run_id": cfg["run_id"],
        "thread_id": str(cfg["thread_id"]),
    }
    event = {
        **deepcopy(observation),
        "factory_exited": False,
        "execution_runtime": True,
        "access_context": runtime.access_context,
    }
    factory_events.append(event)
    try:
        # FastMCP's in-memory transport is the declared MCP fixture, not a schema mock.
        async with AsyncExitStack() as stack:
            tools = []
            if observation["has_disabled_plugin"]:
                adapter = await stack.enter_async_context(MCPAdapter(Client(mcp)))
                mcp_connection_count += 1
                tools = await adapter.list_tools()
            graph = build_graph(observation, scope["mode"], tools)
            event["topology"] = topology(graph)
            yield graph
    finally:
        event["factory_exited"] = True
        # Official checkpoint read determines interrupt retention, not factory exit.
        async with get_client(
            url=os.environ["PHASE0_AGENT_SERVER_URL"],
            headers={"authorization": "Bearer " + os.environ["PHASE0_UI_TOKEN"]},
        ) as client:
            checkpoint = await client.threads.get_state(scope["thread"])
        paused = any(task.get("interrupts") for task in checkpoint.get("tasks", []))
        scope["paused"] = paused
        if not paused:
            await release(reference)
        finished.setdefault(str(cfg["run_id"]), asyncio.Event()).set()


def build_graph(observation, mode, tools):
    middleware = [
        SnapshotMiddleware(observation, mode),
        HumanInTheLoopMiddleware(
            interrupt_on={
                tool.name: (
                    {"allowed_decisions": ["approve", "reject"]}
                    if mode == "hitl"
                    else False
                )
                for tool in tools
            }
        ),
    ]
    return create_agent(
        ProbeModel(
            responses=[],
            tool_name=tools[0].name if tools else None,
            units=observation.get("ordinary_configuration", {}).get("units", "mm"),
        ),
        tools=[StructuredTool.from_function(local_echo), *tools],
        middleware=middleware,
        state_schema=ProbeState,
    )


async def state_route(request: Request):
    return JSONResponse(
        {
            "references": reference_count(),
            "admissions": admissions,
            "factories": factory_events,
            "dispatches": dispatches,
            "old_resource_stopped": old_resource_stopped,
            "effective_resource_revision": resource_revision,
            "pending_apply": resource_revision != desired_resource_revision,
            "released_candidates": released_candidates,
            "mcp_connection_count": mcp_connection_count,
            "inspection_topologies": inspection_topologies,
        }
    )


async def configure_route(request: Request):
    global desired_resource_revision
    body = await request.json()
    async with lock:
        if body.get("mutate_nested"):
            configuration["ordinary"]["nested"]["precision"][0] = 9
        if "ordinary" in body:
            configuration["ordinary"] = body["ordinary"]
        if "enabled" in body:
            configuration["enabled"] = body["enabled"]
        configuration["revision"] += 1
        if body.get("initialize") and not admissions:
            configuration["revision"] = 1
        if body.get("resource_change"):
            desired_resource_revision += 1
    return JSONResponse({"revision": configuration["revision"]})


async def barrier_route(request: Request):
    thread = request.path_params["thread"]
    if request.method == "GET":
        await reached.setdefault(thread, asyncio.Event()).wait()
    else:
        continue_events.setdefault(thread, asyncio.Event()).set()
    return JSONResponse({"reached": True})


async def maintenance_route(request: Request):
    global maintenance
    async with lock:
        action = (await request.json())["action"]
        if action == "finish":
            maintenance = False
        elif reference_count():
            return JSONResponse({"status": "busy"})
        else:
            maintenance = True
    return JSONResponse({"status": "accepted"})


async def finished_route(request: Request):
    await finished.setdefault(request.path_params["run"], asyncio.Event()).wait()
    return JSONResponse({"finished": True})


async def reconcile_route(request: Request):
    """Reconcile a known rejection by official run metadata, not a timeout."""
    thread = (await request.json())["thread"]
    async with get_client(
        url=os.environ["PHASE0_AGENT_SERVER_URL"],
        headers={"authorization": "Bearer " + os.environ["PHASE0_UI_TOKEN"]},
    ) as client:
        runs = await client.runs.list(thread)
    accepted = {run["metadata"].get("probe_scope_ref") for run in runs}
    candidates = [
        key
        for key, s in scopes.items()
        if s["thread"] == thread and not s["entered"] and key not in accepted
    ]
    for key in candidates:
        await release(key)
        released_candidates.append(key)
    return JSONResponse({"released": candidates})


app = Starlette(
    routes=[
        Route("/probe/state", state_route),
        Route("/probe/configure", configure_route, methods=["POST"]),
        Route("/probe/barrier/{thread}", barrier_route, methods=["GET", "POST"]),
        Route("/probe/finished/{run}", finished_route),
        Route("/probe/maintenance", maintenance_route, methods=["POST"]),
        Route("/probe/reconcile", reconcile_route, methods=["POST"]),
    ]
)
