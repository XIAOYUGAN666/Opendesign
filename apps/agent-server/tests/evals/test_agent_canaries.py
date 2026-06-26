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


def test_rfem_create_i_beam_canary_is_removed() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)

    assert all(not case.id.startswith("rfem_create") for case in cases)


@pytest.mark.asyncio
async def test_agent_canaries_assert_governance_trace() -> None:
    results = await run_eval_cases(load_eval_cases(BUILTIN_CASES_PATH))

    failures = {
        result.case_id: result.failures
        for result in results
        if not result.passed
    }
    assert failures == {}
