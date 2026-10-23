from langchain_core.messages import ToolMessage
from tests.agent.test_knowledge_source_boundary import source, message, draft
from app.agent.params.subagents.knowledge_researcher.middleware import validate_research_result


def test_two_tasks_same_local_evidence_key_do_not_share_snapshot_identity():
    first = source()
    second = source("b" * 64)
    first_result = validate_research_result(draft(), [message(first)])
    second_result = validate_research_result(draft(
        f"Answer [{second.source_id}]", (second.source_id,)),
        [message(second, snapshot=second.snapshot_id)])
    assert first_result.outcome == second_result.outcome == "answered"
    assert first_result.sources[0].source_id != second_result.sources[0].source_id


def test_source_record_must_belong_to_actual_child_search_call():
    forged = message(source(search="another-search"))
    assert validate_research_result(draft(), [forged]).outcome == "failed"


def test_malformed_artifact_is_safe_business_failure():
    malformed = ToolMessage(content="untrusted", name="search_knowledge",
                            tool_call_id="search-1", artifact={"sources": []})
    assert validate_research_result(draft(), [malformed]).outcome == "failed"
