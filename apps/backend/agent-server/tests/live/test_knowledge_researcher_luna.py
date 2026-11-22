"""Opt-in billable proof of the current native task with a synthetic knowledge API."""

import json
import os
from uuid import UUID

import pytest
from deepagents import create_deep_agent
from langchain_core.messages import HumanMessage, ToolMessage

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import create_knowledge_researcher
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.fixtures.knowledge_subagent_agent import DeterministicParentModel, SyntheticAuthority

pytestmark = [
    pytest.mark.live_luna,
    pytest.mark.skipif(
        os.getenv("RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS") != "1",
        reason="explicit opt-in for billable Luna requests",
    ),
]


@pytest.mark.asyncio
async def test_real_luna_reads_scoped_synthetic_evidence_through_native_task():
    key = os.environ.get("OPENAI_API_KEY")
    assert key, "Luna live probe requires OPENAI_API_KEY"
    child = create_knowledge_researcher(
        model_environment=ModelEnvironment(key, ""),
        context=KnowledgeResearchContext(thread_id=UUID(int=1), logical_run_id=UUID(int=2)),
        client=(source := SyntheticAuthority()), engine_factory=source.engine,
    )
    parent = create_deep_agent(
        model=DeterministicParentModel(), subagents=[child],
        middleware=[RunActivityMiddleware(effective_run_context=None)],
    )
    result = await parent.ainvoke({"messages": [HumanMessage(content="用 search_lexical 查合成跨度。")]})
    task = next(message for message in result["messages"]
                if isinstance(message, ToolMessage) and message.name == "task")
    output = json.loads(task.content)
    assert any(item["value"] == 12 for item in output["items"]) and output["citations"]
