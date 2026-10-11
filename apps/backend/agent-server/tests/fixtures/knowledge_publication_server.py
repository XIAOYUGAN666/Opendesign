"""Production hooks and standard task path; only model/retrieval I/O is synthetic."""
from contextlib import asynccontextmanager
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime
from starlette.applications import Starlette
from deepagents import create_deep_agent

from app.security import auth as authorization
from app.security.run_requests import RunRequestMiddleware
from app.agent.run_config import normalize_run_config
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import create_knowledge_researcher
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from app.agent.params.middleware.knowledge_citations.middleware import KnowledgeCitationsMiddleware
from tests.fixtures.knowledge_subagent_agent import (
    DeterministicChildModel, DeterministicParentModel, SyntheticSearchClient, _last_human,
)


async def available_binding(binding):
    pass  # External Business API availability only; real thread metadata retained.


authorization._revalidate_binding = available_binding
auth = authorization.auth
app = Starlette()
app.add_middleware(RunRequestMiddleware)


class Child(DeterministicChildModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        output = result.generations[0].message
        if "reject-child" in _last_human(messages):
            for call in output.tool_calls:
                if call["name"] == "KnowledgeResearchDraft":
                    call["args"] = {"summary": "REJECTED_CANDIDATE_PROBE",
                                    "cited_source_ids": [], "limitations": []}
                    output.content = "REJECTED_CANDIDATE_PROBE"
        return result


class Parent(DeterministicParentModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        output = result.generations[0].message
        if not output.tool_calls and "reject-root" in _last_human(messages):
            output.content = "REJECTED_CANDIDATE_PROBE"
        return result


@asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    child = create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(), model=Child(), client=SyntheticSearchClient())
    yield create_deep_agent(model=Parent(), subagents=[child],
        middleware=[KnowledgeCitationsMiddleware(knowledge_subagent_name=child["name"])],
    ).with_config(normalize_run_config(None))
