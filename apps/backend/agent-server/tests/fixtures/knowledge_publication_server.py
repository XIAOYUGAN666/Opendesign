"""Production hooks and standard task path; only model/retrieval I/O is synthetic."""

import base64
from contextlib import asynccontextmanager

from app.agent.agent import _run_identifiers
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.schemas import VisualPart
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualScopeMiddleware,
)
from app.agent.run_config import normalize_run_config
from app.agent.run_context import EffectiveRunContext
from app.permission_profile.types import ApplicationPermissionProfile
from app.security import auth as authorization
from app.security.run_requests import RunRequestMiddleware
from deepagents import create_deep_agent
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime
from starlette.applications import Starlette
from tests.fixtures.knowledge_subagent_agent import (
    DeterministicChildModel,
    DeterministicParentModel,
    SyntheticSearchClient,
    _last_human,
)


async def available_binding(binding):
    pass  # External Business API availability only; real thread metadata retained.


authorization._revalidate_binding = available_binding


async def _fixture_permission_profile():
    # Trusted permission authority for the isolated, synthetic retrieval server.
    from app.agent.plugin_runtime.run_scope import get_plugin_runtime_composition
    from app.agent.plugin_runtime.types import HostSnapshotV2

    composition = get_plugin_runtime_composition()
    # This isolated server's explicit inventory owns no installed plugins.
    # Keep production acquisition/pinning and the same Host across messages.
    async with composition.writer_lock:
        registry = composition.registry
        await registry.replace(
            HostSnapshotV2.model_validate(
                {
                    "schemaVersion": 2,
                    "hostGeneration": registry.host_generation
                    or "00000000-0000-0000-0000-000000000021",
                    "revision": registry.revision + 1,
                    "leaseTtlSeconds": 30,
                    "connectors": [],
                    "installations": [],
                    "executionObservations": [],
                }
            )
        )
    return ApplicationPermissionProfile(
        profile="ask_user",
        revision=1,
        schemaVersion=1,
        updatedAt="2026-10-14T00:00:00Z",
    )


authorization._capture_permission_profile = _fixture_permission_profile
auth = authorization.auth
app = Starlette()
app.add_middleware(RunRequestMiddleware)


PRIVATE_BYTES = base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_SERVER_VISUAL").decode()


class Service(SyntheticSearchClient):
    async def search(self, **kwargs):
        result = await super().search(**kwargs)
        if "private-result" in str(kwargs["query"]):
            evidence = result.evidence[0].model_copy(
                update={
                    "point_kind": "image",
                    "has_visual": True,
                    "mime_type": "image/png",
                }
            )
            return result.model_copy(
                update={
                    "evidence": (evidence,),
                    "visual_parts": (
                        VisualPart(
                            evidence_key=evidence.evidence_key,
                            mime_type="image/png",
                            data_base64=PRIVATE_BYTES,
                        ),
                    ),
                }
            )
        return result


class Child(DeterministicChildModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(
            messages, stop=stop, run_manager=run_manager, **kwargs
        )
        output = result.generations[0].message
        if PRIVATE_BYTES in str(messages) and not output.tool_calls:
            output.content = "已读取私有视觉输入。"
        return result


class Parent(DeterministicParentModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(
            messages, stop=stop, run_manager=run_manager, **kwargs
        )
        output = result.generations[0].message
        if not output.tool_calls and "reject-root" in _last_human(messages):
            output.content = "REJECTED_CANDIDATE_PROBE"
        return result


@asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    effective = None
    if runtime.execution_runtime is not None:
        thread_id, run_id = _run_identifiers(config)
        _, binding = await authorization._bound_thread_metadata(thread_id)
        effective = EffectiveRunContext(
            web_access_enabled=False,
            thread_id=thread_id,
            logical_run_id=run_id,
            workspace_id=binding.workspace_id,
            workspace_binding_version=binding.workspace_binding_version,
            permission_profile="ask_user",
            permission_profile_revision=1,
            reviewer_route="human",
        )
    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=Child(),
        client=Service(),
    )
    yield create_deep_agent(
        model=Parent(),
        subagents=[child],
        middleware=[
            RunActivityMiddleware(effective_run_context=effective),
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"]),
        ],
    ).with_config(normalize_run_config(None))
