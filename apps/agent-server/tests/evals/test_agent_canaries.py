from __future__ import annotations

import pytest

from app.evals.runner import BUILTIN_CASES_PATH, load_eval_cases, run_eval_cases


def test_canary_cases_are_data_driven() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)

    assert [case.id for case in cases][:2] == [
        "current_weather_nanjing",
        "provider_status_no_model_guessing",
    ]
    assert all(case.expectedTaskClass != "knowledge_query" for case in cases)


def test_rfem_create_i_beam_canary_exists() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)
    case = next(item for item in cases if item.id == "rfem_create_1m_i_beam")

    assert case.expectedTaskClass == "software_write"
    assert case.expectedWorkflow == "software_write"


@pytest.mark.asyncio
async def test_rfem_create_i_beam_canary_records_normalized_trace() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)
    case = next(item for item in cases if item.id == "rfem_create_1m_i_beam")

    result = (await run_eval_cases([case]))[0]

    assert result.passed is True
    assert result.trace["normalized_intent"]["targetSystem"] == "rfem"
    assert result.trace["normalized_intent"]["targetObject"] == "steel_i_beam"
    assert result.trace["final_response_present"] is True


@pytest.mark.asyncio
async def test_agent_canaries_assert_governance_trace() -> None:
    results = await run_eval_cases(load_eval_cases(BUILTIN_CASES_PATH))

    failures = {
        result.case_id: result.failures
        for result in results
        if not result.passed
    }
    assert failures == {}
