from types import SimpleNamespace

import pytest
from langchain_core.messages import HumanMessage
from app.agent.params.subagents.knowledge_researcher.contracts_generated import EvidenceLocator
from tests.evals.knowledge_retrieval.evaluators import (
    answer_correctness,
    answer_relevance,
    context_delivery,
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
    assert task["items"][0]["claim"] == "合成跨度为 12 米。"
    assert task["outcome"] == "complete" and task["citations"][0]["locations"][0]["physicalPage"] == 1
    run = SimpleNamespace(outputs=observed)
    example = SimpleNamespace(
        outputs={
            "required_answer_terms": ["12 米"],
            "topic_terms": ["跨度"],
            "required_evidence": [{"location": {"kind": "page", "physicalPage": 1}}],
        }
    )
    assert answer_correctness(run, example)["score"] == 1
    assert answer_relevance(run, example)["score"] == 1
    assert context_delivery(run, example)["score"] == 1


@pytest.mark.parametrize("location,excerpt,needs_visual", [
    ({"kind": "document", "paragraph": 2}, "木材设计章节", False),
    ({"kind": "slide", "slideNumber": 2}, "节点图", True),
    ({"kind": "sheet", "sheetName": "Loads", "cellRange": "B2:D6"}, "跨度 8 m", False),
    ({"kind": "web", "fragment": "design"}, "连接设计", False),
    ({"kind": "image"}, "试件照片", True),
])
def test_parent_delivery_distinguishes_format_location_and_required_content(location, excerpt, needs_visual):
    citation = EvidenceLocator.model_validate({
        "canonicalRevisionId": "00000000-0000-0000-0000-000000000001",
        "blockId": "00000000-0000-0000-0000-000000000002",
        "location": location,
    }).model_dump(mode="json", by_alias=True)
    packet = {"status": "verified", "citations": [citation], "quotes": [{"locator": citation, "text": excerpt}], "visuals": []}
    run = SimpleNamespace(outputs={"tasks": {"task": packet}})
    example = SimpleNamespace(outputs={"required_evidence": [{"location": location, "excerpt_terms": [excerpt], "visual": needs_visual}]})
    assert context_delivery(run, example)["score"] == (0 if needs_visual else 1)
    if needs_visual:
        packet["visuals"] = [{"canonicalRevisionId": citation["canonicalRevisionId"], "location": location}]
        assert context_delivery(run, example)["score"] == 1
    packet["quotes"] = []
    assert context_delivery(run, example)["score"] == 0
