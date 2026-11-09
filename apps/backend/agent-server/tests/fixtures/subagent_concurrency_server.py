import asyncio
import json
import os
from types import SimpleNamespace
from collections import Counter
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime
from contextlib import asynccontextmanager
from starlette.applications import Starlette
from app.security.run_requests import RunRequestMiddleware
from tests.agent.test_subagent_concurrency import InvocationProbe, ParentModel, wave
from tests.fixtures.knowledge_subagent_agent import SyntheticSearchClient
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from app.security import auth as authorization
from app.permission_profile.types import ApplicationPermissionProfile
from app.agent.approval_state import ApprovalStateError
from app.agent.plugin_runtime.run_scope import PLUGIN_SCOPE_KEY
from app.agent.run_context import EffectiveRunContext
from app.workspace_runtime import environment as permission_environment
from langgraph_sdk import get_client
from langgraph.types import interrupt


async def available_binding(binding):
    """Only the external Business API binding lookup is replaced."""
    pass


authorization._revalidate_binding = available_binding


async def _fixture_permission_profile():
    from app.agent.plugin_runtime.run_scope import get_plugin_runtime_composition
    from app.agent.plugin_runtime.types import HostSnapshotV2
    composition = get_plugin_runtime_composition()
    async with composition.writer_lock:
        registry = composition.registry
        await registry.replace(HostSnapshotV2.model_validate({
            "schemaVersion": 2, "hostGeneration": registry.host_generation or "00000000-0000-0000-0000-000000000022",
            "revision": registry.revision + 1, "leaseTtlSeconds": 30,
            "connectors": [], "installations": [], "executionObservations": [],
        }))
    from app.agent.approval_state import ApprovalStateClient
    import importlib
    current_environment = importlib.import_module("app.workspace_runtime.environment")
    current_environment.load_permission_profile_control_environment = _fixture_permission_environment
    ApprovalStateClient.read_pending = _fixture_generic_pending
    return ApplicationPermissionProfile(profile="ask_user", revision=1,
        schemaVersion=1, updatedAt="2026-10-14T00:00:00Z")


authorization._capture_permission_profile = _fixture_permission_profile


def _fixture_permission_environment(_environment):
    # The server-process harness supplies this real transport and fixture token.
    return permission_environment.PermissionProfileControlEnvironment(
        agent_server_url=os.environ["AGENT_SERVER_URL"],
        agent_server_runtime_token=os.environ["AGENT_SERVER_UI_TOKEN"])


async def _fixture_generic_pending(self, thread_id):
    from app.agent.plugin_runtime.run_scope import resolve_logical_scope
    # This fixture tests generic child interrupts, not product approval parsing.
    # Read actual official state and previously accepted server Run metadata.
    async with get_client(url=self._environment.agent_server_url, headers={
        "Authorization": "Bearer " + self._environment.agent_server_runtime_token.get_secret_value()
    }) as client:
        state = await client.threads.get_state(str(thread_id))
        interrupts = [item for task in state.get("tasks", []) for item in task.get("interrupts", [])]
        if not interrupts:
            raise ApprovalStateError("APPROVAL_INTERRUPT_STALE")
        runs = await client.runs.list(str(thread_id), limit=1)
        reference = runs[0].get("metadata", {}).get(PLUGIN_SCOPE_KEY) if runs else None
        if not reference:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        scope = resolve_logical_scope(reference, thread_id)
        _, binding = await authorization._bound_thread_metadata(thread_id)
        profile = scope.permission_profile
        effective = EffectiveRunContext(web_access_enabled=False, thread_id=thread_id, logical_run_id=scope.logical_run_id,
            plugin_scope_ref=scope.reference, workspace_id=binding.workspace_id,
            workspace_binding_version=binding.workspace_binding_version,
            permission_profile=profile.profile, permission_profile_revision=profile.revision,
            reviewer_route="human")
        return SimpleNamespace(effective_run_context=effective)


auth = authorization.auth

app = Starlette()
app.add_middleware(RunRequestMiddleware)
business_calls = Counter()

class Service(SyntheticSearchClient):
    async def search_context(self, context_id, request):
        query = request.queries[0].text
        if query == "approval":
            await asyncio.sleep(0.1)
            interrupt({"question": "approve child search"})
        await asyncio.sleep(0.05)
        business_calls[query] += 1
        return await super().search_context(context_id, request)

class MeasuredParent(ParentModel):
    probe: object
    worker_limit: object
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        resuming = any(getattr(m, "type", None) == "human" and m.content == "interrupt"
                       for m in messages)
        results = [m for m in messages if isinstance(m, ToolMessage)]
        if resuming and not results:
            return ChatResult(generations=[ChatGeneration(message=wave(["completed", "approval"]))])
        if len(results) >= (2 if resuming else 6):
            p = self.probe
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=json.dumps({
                "worker_limit": self.worker_limit,
                "task_limits": [c.get("max_concurrency") for c in p.configs],
                "samples": p.samples,
                "business_calls": dict(business_calls),
            })))])
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

@asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    probe = InvocationProbe()
    from deepagents import create_deep_agent
    from app.agent.params.subagents.knowledge_researcher.definition import create_knowledge_researcher
    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
    from app.agent.params.middleware.run_activity import RunActivityMiddleware
    from uuid import UUID
    from tests.fixtures.knowledge_subagent_agent import DeterministicChildModel
    child = create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(thread_id=UUID(int=1), logical_run_id=UUID(int=2)),
        model=DeterministicChildModel(), client=Service())
    yield create_deep_agent(model=MeasuredParent(probe=probe, worker_limit=config.get("max_concurrency"),
        responses=[wave([f"task-{i}" for i in range(4)]),wave(["task-4", "task-5"])]),
        subagents=[child], middleware=[probe, RunActivityMiddleware(effective_run_context=None)])
