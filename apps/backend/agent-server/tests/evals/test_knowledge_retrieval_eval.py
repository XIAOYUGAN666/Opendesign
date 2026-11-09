from types import SimpleNamespace

import pytest
from langchain_core.messages import HumanMessage
from tests.evals.knowledge_retrieval.evaluators import (
    answer_correctness,
    answer_relevance,
    extract_observed_agent_output,
)
from tests.fixtures.knowledge_subagent_agent import agent


@pytest.mark.asyncio
async def test_offline_evaluators_read_actual_task_and_same_message_data() -> None:
    state = await agent.ainvoke(
        {"messages": [HumanMessage(content="知识库成功", id="eval-1")]}
    )
    observed = extract_observed_agent_output(state)
    task = next(iter(observed["tasks"].values()))
    assert task["answer"] == "合成跨度为 12 米。"
    assert task["status"] == "verified" and task["citations"][0]["location"]["physicalPage"] == 1
    run = SimpleNamespace(outputs=observed)
    example = SimpleNamespace(
        outputs={
            "required_answer_terms": ["12 米"],
            "topic_terms": ["跨度"],
        }
    )
    assert answer_correctness(run, example)["score"] == 1
    assert answer_relevance(run, example)["score"] == 1
