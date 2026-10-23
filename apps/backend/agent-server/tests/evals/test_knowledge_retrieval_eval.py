from types import SimpleNamespace

from langchain_core.messages import HumanMessage
import pytest

from tests.evals.knowledge_retrieval.evaluators import (
    answer_correctness,
    answer_relevance,
    extract_observed_agent_output,
    groundedness,
    retrieval_relevance,
)
from tests.fixtures.knowledge_subagent_agent import agent


@pytest.mark.asyncio
async def test_offline_evaluators_read_actual_task_and_same_message_data() -> None:
    state = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功", id="eval-1")]})
    observed = extract_observed_agent_output(state)
    evidence_key = next(iter(observed["tasks"].values()))["sources"][0]["evidence_key"]
    run = SimpleNamespace(outputs=observed)
    example = SimpleNamespace(
        outputs={
            "required_answer_terms": ["12 米"],
            "topic_terms": ["跨度"],
            "relevant_evidence_keys": [evidence_key],
        }
    )
    assert answer_correctness(run, example)["score"] == 1
    assert answer_relevance(run, example)["score"] == 1
    assert groundedness(run, example)["score"] == 1
    assert retrieval_relevance(run, example)["score"] == 1


@pytest.mark.asyncio
async def test_evaluators_reject_invented_citation() -> None:
    state = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功", id="eval-2")]})
    observed = extract_observed_agent_output(state)
    observed["answer"] += " invented [" + "b" * 64 + ":invented]"
    assert groundedness(SimpleNamespace(outputs=observed), {})["score"] == 0
