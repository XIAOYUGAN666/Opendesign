import asyncio
import json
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
from langgraph.types import interrupt


async def available_binding(binding):
    """Only the external Business API binding lookup is replaced."""
    pass


authorization._revalidate_binding = available_binding
auth = authorization.auth

app = Starlette()
app.add_middleware(RunRequestMiddleware)
business_calls = Counter()

class Service(SyntheticSearchClient):
    async def search(self, **kwargs):
        if kwargs["query"] == "approval":
            await asyncio.sleep(0.1)
            interrupt({"question": "approve child search"})
        await asyncio.sleep(0.05)
        business_calls[kwargs["query"]] += 1
        return await super().search(**kwargs)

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
                "child_limits": [c.get("max_concurrency") for c in p.configs],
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
    from tests.fixtures.knowledge_subagent_agent import DeterministicChildModel
    from tests.agent.test_subagent_concurrency import TaskIdentityProbe
    child = create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(), model=DeterministicChildModel(), client=Service())
    child["runnable"] = probe.wrap(child["runnable"])
    yield create_deep_agent(model=MeasuredParent(probe=probe, worker_limit=config.get("max_concurrency"),
        responses=[wave([f"task-{i}" for i in range(4)]),wave(["task-4", "task-5"])]),
        subagents=[child], middleware=[TaskIdentityProbe()])
