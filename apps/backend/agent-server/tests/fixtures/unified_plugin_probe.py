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


if os.environ.get("P02_AGENT_ROOT"):
    # P02 is a separate isolated application. P01's graph/auth above remain intact.
    import hashlib
    import json
    from contextvars import ContextVar
    from types import SimpleNamespace
    from unittest.mock import patch
    from uuid import UUID

    import httpx
    from deepagents.backends import StateBackend
    from deepagents.backends.protocol import ExecuteResponse, SandboxBackendProtocol
    from langgraph.graph import END
    from pydantic import SecretStr
    from starlette.middleware import Middleware
    from starlette.middleware.base import BaseHTTPMiddleware

    from app.agent.approval_state import ApprovalStateClient
    from app.agent.composition import build_agent_graph
    from app.agent.params.middleware.approval.gate import (
        ATTEMPT_NAMESPACE,
        ExecutionAttemptRepository,
        ExecutionGate,
        ExecutionGateError,
        ExecutionPermit,
        attempt_key,
    )
    from app.agent.params.middleware.approval.grants import (
        ExactActionGrantDescriptor,
        issue_exact_action_grant,
    )
    from app.agent.params.middleware.approval.normalizer import ActionNormalizer
    from app.agent.params.middleware.approval.types import ActionIdentity
    from app.agent.params.middleware.workspace_session import WorkspaceSessionMiddleware
    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.run_config import GRAPH_SCHEMA_VERSION
    from app.agent.run_context import EffectiveRunContext
    from app.security.approval_resume import (
        ApprovalResumeCoordinator,
        ApprovalResumeMiddleware,
    )
    from app.security.auth import allow_thread_update
    from app.workspace_runtime.environment import PermissionProfileControlEnvironment
    from app.workspace_runtime.session import (
        WorkspaceExecutionSession,
        WorkspaceLease,
        WorkspaceSnapshot,
    )
    from app.workspace_runtime.workspace_draft import DraftReference
    from app.workspaces.thread_binding import ThreadBinding

    p02_auth = Auth()
    p02_scopes = {}
    p02_model_calls = 0
    p02_dispatches = []
    p02_topologies = []
    p02_sessions = {}
    p02_owner_observations = {}
    p02_tickets = {}
    p02_write_context = ContextVar("probe_restricted_write", default=None)
    p02_store = None  # Assigned only from official ServerRuntime.store.
    p02_between = {}
    p02_continue = {}
    p02_execution_reached = {}
    p02_execution_continue = {}

    def p02_client():
        return get_client(
            url=os.environ["PHASE0_AGENT_SERVER_URL"],
            headers={"authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]},
        )

    def p02_coordinator():
        # Late environment binding: the test process owns this singleton.
        if not hasattr(p02_coordinator, "instance"):
            p02_coordinator.instance = ApprovalResumeCoordinator(
                ApprovalStateClient(
                    PermissionProfileControlEnvironment(
                        agent_server_url=os.environ["PHASE0_AGENT_SERVER_URL"],
                        agent_server_runtime_token=SecretStr(
                            os.environ["PHASE0_INTERNAL_TOKEN"]
                        ),
                    )
                )
            )
        return p02_coordinator.instance

    @p02_auth.authenticate
    async def p02_authenticate(authorization: str | None = None):
        token = (authorization or "").removeprefix("Bearer ")
        for key, identity in (
            ("PHASE0_UI_TOKEN", "ui"),
            ("PHASE0_INTERNAL_TOKEN", "runtime"),
        ):
            if compare_digest(token, os.environ[key]):
                return {"identity": identity, "permissions": ["probe"]}
        raise Auth.exceptions.HTTPException(status_code=401, detail="Unauthorized")

    @p02_auth.on
    async def p02_allow(ctx, value):
        return True  # Test-owned routes only.

    @p02_auth.on.threads.update
    async def p02_update(ctx, value):
        ticket = p02_write_context.get()
        if not ticket and ctx.user.identity == "runtime":
            return await allow_thread_update(ctx, value)
        if not ticket and ctx.user.identity == "ui":
            # Preserve UI authorization for official cancel/metadata operations.
            # Arbitrary state POST is denied earlier by P02Boundary.
            return True
        # AuthContext contains no Request/scope. ContextVar is the proposed narrow
        # application adapter, not an official AuthContext field or production code.
        return bool(
            ctx.user.identity == "runtime"
            and ticket
            and str(value["thread_id"]) == ticket["thread"]
            and p02_scopes[ticket["thread"]]["phase"] == "ending"
        )

    @p02_auth.on.threads.create_run
    async def p02_admit(ctx, value):
        if ctx.user.identity != "ui":
            return False
        thread = str(value["thread_id"])
        scope = p02_scopes.get(thread)
        if scope and scope["phase"] == "ending":
            raise Auth.exceptions.HTTPException(status_code=409, detail="ending")
        if not scope or scope["phase"] == "ended":
            kwargs = value["kwargs"]
            content = ((kwargs.get("input") or {}).get("messages") or [{}])[-1].get(
                "content", ""
            )
            p02_scopes[thread] = {
                "phase": "active",
                "logical": str(uuid4()),
                "mode": content,
            }
        return True

    class P02Boundary(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            path = request.url.path
            # Official Threads.create(supersteps=...) also writes state.
            if (
                path == "/threads"
                and request.method == "POST"
                and "supersteps" in await request.json()
            ):
                return JSONResponse(
                    {"error": "restrictedWriteRequired"}, status_code=403
                )
            if (
                path.startswith("/threads/")
                and path.endswith("/state")
                and request.method == "POST"
            ):
                body = await request.json()
                nonce = request.headers.get("x-probe-internal-intent")
                ticket = p02_tickets.pop(nonce, None)
                thread = path.split("/")[2]
                digest = hashlib.sha256(
                    json.dumps(body, sort_keys=True).encode()
                ).hexdigest()
                if (
                    not ticket
                    and not nonce
                    and request.headers.get("authorization")
                    == "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]
                ):
                    return await call_next(
                        request
                    )  # Actual production runtime Auth denies.
                if (
                    not ticket
                    or ticket["thread"] != thread
                    or ticket["digest"] != digest
                ):
                    return JSONResponse(
                        {"error": "restrictedWriteRequired"}, status_code=403
                    )
                async with p02_client() as client:
                    current = await client.threads.get_state(thread)
                if (
                    current["checkpoint"]["checkpoint_id"] != ticket["checkpoint"]
                    or p02_scopes[thread]["phase"] != ticket["phase"]
                ):
                    return JSONResponse({"error": "staleIntent"}, status_code=409)
                context_token = p02_write_context.set(ticket)
                try:
                    return await call_next(request)
                finally:
                    p02_write_context.reset(context_token)
            return await call_next(request)

    class P02ResumeBoundary(ApprovalResumeMiddleware):
        def __init__(self, app):
            super().__init__(app, coordinator=p02_coordinator())

        async def dispatch(self, request, call_next):
            thread = (
                request.url.path.split("/")[2]
                if request.url.path.startswith("/threads/")
                else None
            )
            if (
                thread in p02_scopes
                and p02_scopes[thread]["phase"] == "ending"
                and request.method == "POST"
                and not request.url.path.endswith("/state")
            ):
                return JSONResponse({"error": "ending"}, status_code=409)
            return await super().dispatch(request, call_next)

    class P02Model(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

        async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
            global p02_model_calls
            p02_model_calls += 1
            if messages[-1].content == "after-ended-answer":
                msg = AIMessage(content="new message accepted after END")
            elif not any(isinstance(m, AIMessage) for m in messages):
                msg = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "completed-prior",
                            "name": "write_file",
                            "args": {
                                "file_path": "/workspace/completed-prior",
                                "content": "fixture",
                            },
                        }
                    ],
                )
            elif (
                isinstance(messages[-1], ToolMessage)
                and messages[-1].name != "write_file"
            ):
                msg = AIMessage(content="continued after decision")
            else:
                msg = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": f"pending-{index}",
                            "name": "execute",
                            "args": {"command": f"echo fixture-{index}"},
                        }
                        for index in range(2)
                    ],
                )
            return ChatResult(generations=[ChatGeneration(message=msg)])

    class P02Backend(StateBackend, SandboxBackendProtocol):
        def __init__(self, thread=None, mode=None):
            super().__init__()
            self.thread = thread
            self.mode = mode

        @property
        def id(self):
            return "test-only-virtual"

        def execute(self, command, **kwargs):
            p02_dispatches.append({"thread": self.thread, "command": command})
            return ExecuteResponse(output="fixture", exit_code=0)

        async def aexecute(self, command, **kwargs):
            if self.mode == "respond-first":
                p02_execution_reached.setdefault(self.thread, asyncio.Event()).set()
                await p02_execution_continue.setdefault(
                    self.thread, asyncio.Event()
                ).wait()
            return self.execute(command, **kwargs)

        async def awrite(self, file_path, content):
            return await super().awrite(file_path, content)

    class P02ReadOnlyApi:
        """No business API writes: only a controlled owner-boundary observation."""

        def __init__(self):
            self.observed = []

        async def interrupt_workspace_run_lease(self, lease_id):
            self.observed.append(("interrupt_lease", str(lease_id)))

    class P02Session:
        def __init__(self, effective, mode):
            self.effective_run_context = effective
            self.owner = None
            self.finished = 0
            if mode == "workspace-draft":
                task_id = effective.workspace_task_id
                reference = DraftReference(
                    task_id=task_id,
                    overlay_version=1,
                    logical_run_id=effective.logical_run_id,
                    interrupt_id=str(uuid4()),
                )

                async def collect_result(**kwargs):
                    return SimpleNamespace(operations=())

                async def mark_interrupted(record):
                    return None

                self.owner = WorkspaceExecutionSession(
                    api=P02ReadOnlyApi(),
                    lifecycle=SimpleNamespace(mark_interrupted=mark_interrupted),
                    synchronizer=SimpleNamespace(collect_result=collect_result),
                    lease=WorkspaceLease(
                        uuid4(),
                        effective.workspace_id,
                        effective.thread_id,
                        1,
                        "active",
                    ),
                    snapshot=WorkspaceSnapshot(uuid4()),
                    managed=SimpleNamespace(
                        sandbox=None,
                        backend=None,
                        record=SimpleNamespace(network_mode="offline"),
                    ),
                    baseline_entries=(),
                    task=SimpleNamespace(task_id=task_id, overlay_version=1),
                    logical_run_id=effective.logical_run_id,
                    draft_reference=reference,
                )

        async def seal_pending_draft(self, interrupt_id):
            if self.owner:
                reference = await self.owner.seal_pending_draft(interrupt_id)
                p02_owner_observations[str(self.effective_run_context.thread_id)] = {
                    "api_calls": self.owner._api.observed,
                    "draft_reference": reference.storage_value() if reference else None,
                    "owner_public_methods": [
                        name
                        for name in dir(WorkspaceExecutionSession)
                        if not name.startswith("_")
                        and callable(getattr(WorkspaceExecutionSession, name))
                    ],
                }
                return reference
            return None

        async def ensure_workspace(self):
            return None

        async def finish(self, **kwargs):
            self.finished += 1

    # These patches live only in the owned probe process; graph inspection and
    # concurrent execution therefore use the same deterministic model hooks.
    patch(
        "app.agent.params.assembly.create_model_param",
        lambda **kw: P02Model(responses=[]),
    ).start()
    patch(
        "app.agent.params.middleware.runtime.model.create_model",
        lambda *args: P02Model(responses=[]),
    ).start()
    p02_original_before_agent = WorkspaceSessionMiddleware.abefore_agent

    async def p02_seed_existing_grants(middleware, state, runtime):
        update = await p02_original_before_agent(middleware, state, runtime)
        thread = str(middleware.effective_run_context.thread_id)
        scope = p02_scopes[thread]
        if not state.get("thread_approval_grants") and scope.get("seed_grants"):
            update = {**(update or {}), "thread_approval_grants": scope["seed_grants"]}
        return update

    patch.object(
        WorkspaceSessionMiddleware, "abefore_agent", p02_seed_existing_grants
    ).start()

    @asynccontextmanager
    async def p02_make_graph(config: RunnableConfig, runtime: ServerRuntime):
        global p02_store
        p02_store = runtime.store
        cfg = config.get("configurable", {})
        thread = str(cfg.get("thread_id", uuid4()))
        scope = p02_scopes.get(thread, {"logical": str(uuid4()), "mode": "normal"})
        effective = EffectiveRunContext(
            web_access_enabled=False,
            thread_id=UUID(thread),
            logical_run_id=UUID(scope["logical"]),
            workspace_id=UUID("00000000-0000-0000-0000-000000000001"),
            workspace_binding_version=1,
            workspace_task_id=UUID("00000000-0000-0000-0000-000000000002")
            if scope["mode"] == "workspace-draft"
            else None,
            workspace_overlay_version=1 if scope["mode"] == "workspace-draft" else None,
            permission_profile="ask_user",
            permission_profile_revision=1,
            reviewer_route="human",
        )
        if runtime.execution_runtime is not None:
            scope["phase"] = "active"
        session = P02Session(effective, scope["mode"])
        p02_sessions[thread] = session
        if runtime.execution_runtime is not None and "seed_grants" not in scope:
            unrelated = effective.model_copy(update={"logical_run_id": uuid4()})
            unrelated_action = ActionNormalizer().normalize(
                {
                    "id": "other-thread",
                    "name": "execute",
                    "args": {"command": "echo unrelated"},
                }
            )
            scope["seed_grants"] = [
                issue_exact_action_grant(
                    source_interrupt_id="prior-other-thread",
                    action=unrelated_action,
                    effective=unrelated,
                    descriptor=ExactActionGrantDescriptor(
                        normalized_action_hash=unrelated_action.normalized_action_hash
                    ),
                ).storage_value()
            ]
            unrelated_identity = ActionIdentity(
                logical_run_id=str(unrelated.logical_run_id),
                thread_id=str(uuid4()),
                tool_call_id="other-thread",
                workspace_id=str(unrelated.workspace_id),
                workspace_binding_version=1,
                permission_profile_revision=1,
                normalized_action_hash=unrelated_action.normalized_action_hash,
            )
            repository = ExecutionAttemptRepository(runtime.store)
            attempt = await repository.claim(
                identity=unrelated_identity, permit_id=uuid4()
            )
            await repository.mark_unknown(identity=unrelated_identity, attempt=attempt)
        graph = await asyncio.to_thread(
            build_agent_graph,
            backend=P02Backend(thread, scope["mode"]),
            workspace_session=session,
            effective_run_context=effective,
            model_environment=ModelEnvironment("test-only", "test-only"),
        )
        p02_topologies.append(await asyncio.to_thread(topology, graph))
        yield graph
        if runtime.execution_runtime is not None:
            async with p02_client() as client:
                current = await client.threads.get_state(thread)
            if current.get("next"):
                scope["phase"] = "paused"
                scope["interrupt_ids"] = sorted(
                    item["id"]
                    for task in current["tasks"]
                    for item in task.get("interrupts", [])
                )
            else:
                scope["phase"] = "ended"

    async def p02_write(thread, current, values, as_node):
        payload = {
            "values": values,
            "as_node": as_node,
            "checkpoint": current["checkpoint"],
        }
        nonce = str(uuid4())
        p02_tickets[nonce] = {
            "thread": thread,
            "checkpoint": current["checkpoint"]["checkpoint_id"],
            "phase": "ending",
            "digest": hashlib.sha256(
                json.dumps(payload, sort_keys=True).encode()
            ).hexdigest(),
        }
        async with httpx.AsyncClient(
            base_url=os.environ["PHASE0_AGENT_SERVER_URL"], timeout=20
        ) as client:
            response = await client.post(
                f"/threads/{thread}/state",
                json=payload,
                headers={
                    "authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"],
                    "x-probe-internal-intent": nonce,
                },
            )
        response.raise_for_status()
        return response.status_code

    async def p02_end_route(request):
        thread = request.path_params["thread"]
        options = await request.json()
        coordinator = p02_coordinator()
        async with coordinator._locks.setdefault(UUID(thread), asyncio.Lock()):
            scope = p02_scopes[thread]
            async with p02_client() as client:
                current = await client.threads.get_state(thread)
                if not scope.get("claims_before"):
                    records = await p02_store.asearch(ATTEMPT_NAMESPACE, limit=100)
                    scope["claims_before"] = {item.key: item.value for item in records}
                    scope["completed_messages_before"] = [
                        m
                        for m in current["values"]["messages"]
                        if m["type"] == "tool" and m["status"] == "success"
                    ]
                    scope["grants_before"] = current["values"].get(
                        "thread_approval_grants", []
                    )
                if scope["phase"] == "ended":
                    return JSONResponse(
                        {"checkpoint": current["checkpoint"], "idempotent": True}
                    )
                current_group = tuple(scope.get("interrupt_ids", []))
                if (
                    current_group
                    and (UUID(thread), current_group) in coordinator._claimed
                ):
                    return JSONResponse({"error": "respondClaimed"}, status_code=409)
                scope["phase"] = "ending"
                if current["values"].get("workspace_draft"):
                    return JSONResponse(
                        {"owner_settlement": "busy_public_abandon_missing"},
                        status_code=409,
                    )
                if not scope.get("receipts_written"):
                    pending = await coordinator._state_client.read_pending(UUID(thread))
                    if pending is None:
                        return JSONResponse(
                            {"error": "noPendingAuthority"}, status_code=409
                        )
                    calls = {
                        action.tool_call_id
                        for item in pending.interrupts
                        for action in item.payload.actions
                    }
                    identities = [
                        ActionIdentity.from_storage(item["identity"])
                        for item in pending.pending_actions
                    ]
                    if (
                        str(pending.effective_run_context.logical_run_id)
                        != scope["logical"]
                        or {identity.tool_call_id for identity in identities} != calls
                        or any(
                            identity.logical_run_id != scope["logical"]
                            or identity.thread_id != thread
                            for identity in identities
                        )
                    ):
                        return JSONResponse(
                            {"error": "pendingScopeMismatch"}, status_code=409
                        )
                    messages = current["values"]["messages"]
                    # Tool-call IDs may legally recur in a later logical task.
                    # Only receipts after the current pending AI group pair it;
                    # an older completed result must remain historical evidence.
                    anchors = [
                        index
                        for index, message in enumerate(messages)
                        if message["type"] == "ai"
                        and calls
                        == {call["id"] for call in message.get("tool_calls", [])}
                    ]
                    if not anchors:
                        return JSONResponse(
                            {"error": "pendingGroupUnavailable"}, status_code=409
                        )
                    anchor = anchors[-1]
                    completed = {
                        m["tool_call_id"]
                        for m in messages[anchor + 1 :]
                        if m["type"] == "tool"
                    }
                    for identity in identities:
                        if await p02_store.aget(
                            ATTEMPT_NAMESPACE + (identity.thread_id,),
                            attempt_key(identity),
                        ):
                            return JSONResponse(
                                {"error": "externalResultUnknown"}, status_code=409
                            )
                    # Public pending Task.name is the exact interrupted node's
                    # channel writer; inspect it against the real root topology.
                    writers = {
                        task["name"]
                        for task in current["tasks"]
                        if task.get("interrupts")
                    }
                    if len(writers) != 1:
                        return JSONResponse(
                            {"error": "writerGroupUnavailable"}, status_code=503
                        )
                    writer = writers.pop()
                    if writer not in p02_topologies[-1]["nodes"]:
                        raise AssertionError("writer not in actual root graph")
                    receipts = [
                        ToolMessage(
                            content="User abandoned; not executed",
                            tool_call_id=call,
                            name="execute",
                            status="error",
                        ).model_dump(mode="json")
                        for call in sorted(calls - completed)
                    ]
                    status = await p02_write(
                        thread,
                        current,
                        {
                            "messages": receipts,
                            "pending_permission_actions": [],
                            "execution_permits": [],
                        },
                        writer,
                    )
                    current = await client.threads.get_state(thread)
                    scope.update(
                        receipts_written=True,
                        writer=writer,
                        first_write_status=status,
                        interrupt_ids=[
                            item.interrupt_id for item in pending.interrupts
                        ],
                        tool_call_ids=sorted(calls),
                    )
                if options.get("hold"):
                    p02_between.setdefault(thread, asyncio.Event()).set()
                    await p02_continue.setdefault(thread, asyncio.Event()).wait()
                if options.get("fail_second"):
                    return JSONResponse(
                        {"error": "injectedBetweenUpdates"}, status_code=503
                    )
                await p02_write(thread, current, None, END)
                final = await client.threads.get_state(thread)
                if final["next"] or final["tasks"]:
                    raise AssertionError("END did not clear pending tasks")
                claims_after = {
                    item.key: item.value
                    for item in await p02_store.asearch(ATTEMPT_NAMESPACE, limit=100)
                }
                assert claims_after == scope["claims_before"]
                assert len(scope["claims_before"]) >= 2
                assert scope["grants_before"]
                assert all(
                    message in final["values"]["messages"]
                    for message in scope["completed_messages_before"]
                )
                assert (
                    final["values"].get("thread_approval_grants", [])
                    == scope["grants_before"]
                )
                # Real durable Store/repository replay, after END, must not enter its handler.
                prior_call = {
                    "id": "completed-prior",
                    "name": "write_file",
                    "args": {
                        "file_path": "/workspace/completed-prior",
                        "content": "fixture",
                    },
                }
                action = ActionNormalizer().normalize(prior_call)
                prior_record = next(
                    item
                    for item in claims_after.values()
                    if item["state"] == "completed"
                    and item["identity"]["threadId"] == thread
                    and item["identity"]["toolCallId"] == "completed-prior"
                )
                identity = ActionIdentity.from_storage(prior_record["identity"])
                replay_handler_calls = 0

                async def forbidden_replay():
                    nonlocal replay_handler_calls
                    replay_handler_calls += 1
                    return ToolMessage(
                        content="would be duplicate", tool_call_id="completed-prior"
                    )

                try:
                    await ExecutionGate(ExecutionAttemptRepository(p02_store)).dispatch(
                        action=action,
                        identity=identity,
                        permit=ExecutionPermit.issue(
                            permit_id=uuid4(), identity=identity
                        ),
                        handler=forbidden_replay,
                    )
                except ExecutionGateError as error:
                    assert error.category == "EXECUTION_RESULT_UNKNOWN"
                    scope["replay_blocked"] = True
                else:
                    raise AssertionError("completed claim replay permitted")
                assert replay_handler_calls == 0
                scope["claims_after"] = claims_after
                scope["phase"] = "ended"
                return JSONResponse(
                    {
                        "checkpoint": final["checkpoint"],
                        "writer": scope["writer"],
                        "restricted_write_status": scope["first_write_status"],
                    }
                )

    async def p02_state_route(request):
        return JSONResponse(
            {
                "scopes": p02_scopes,
                "model_calls": p02_model_calls,
                "dispatches": p02_dispatches,
                "topologies": p02_topologies,
                "owners": p02_owner_observations,
            }
        )

    async def p02_barrier_route(request):
        thread = request.path_params["thread"]
        if request.method == "GET":
            await p02_between.setdefault(thread, asyncio.Event()).wait()
        else:
            p02_continue.setdefault(thread, asyncio.Event()).set()
        return JSONResponse({"reached": True})

    async def p02_execution_route(request):
        thread = request.path_params["thread"]
        if request.method == "GET":
            await p02_execution_reached.setdefault(thread, asyncio.Event()).wait()
        else:
            p02_execution_continue.setdefault(thread, asyncio.Event()).set()
        return JSONResponse({"reached": True})

    async def p02_production_auth_route(request):
        thread = UUID(request.path_params["thread"])
        metadata = {"graph_schema_version": GRAPH_SCHEMA_VERSION}

        async def binding(thread_id):
            return metadata, ThreadBinding(
                UUID("00000000-0000-0000-0000-000000000001"), 1
            )

        with patch("app.security.auth._bound_thread_metadata", binding):
            allowed = await allow_thread_update(
                SimpleNamespace(user=SimpleNamespace(identity="ui")),
                {"thread_id": thread},
            )
            runtime_allowed = await allow_thread_update(
                SimpleNamespace(user=SimpleNamespace(identity="runtime")),
                {"thread_id": thread},
            )
        return JSONResponse(
            {
                "production_ui_ordinary_write_allowed": bool(allowed),
                "production_runtime_allowed": bool(runtime_allowed),
            }
        )

    p02_app = Starlette(
        routes=[
            Route("/probe/end/{thread}", p02_end_route, methods=["POST"]),
            Route("/probe/state", p02_state_route),
            Route(
                "/probe/between/{thread}", p02_barrier_route, methods=["GET", "POST"]
            ),
            Route("/probe/production-auth/{thread}", p02_production_auth_route),
            Route(
                "/probe/execution/{thread}",
                p02_execution_route,
                methods=["GET", "POST"],
            ),
        ],
        middleware=[Middleware(P02Boundary), Middleware(P02ResumeBoundary)],
    )
