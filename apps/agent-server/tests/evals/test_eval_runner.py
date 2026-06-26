from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.evals.assertions import TraceAssertionError, assert_trace_matches_case
from app.evals.runner import (
    BUILTIN_CASES_PATH,
    EvalCase,
    export_cases_to_langsmith_dataset,
    load_eval_cases,
    run_eval_cases,
)


def test_loads_builtin_trace_eval_cases() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)

    ids = {case.id for case in cases}
    assert ids == {
        "current_weather_nanjing",
        "provider_status_no_model_guessing",
        "disabled_web_search",
        "provider_stopped",
        "software_write_requires_approval",
        "rfem_create_1m_i_beam",
        "software_read_does_not_require_write_approval",
        "unknown_high_risk_asks_user",
        "dynamic_provider_tool_hidden_without_metadata",
    }
    assert all(case.expectedTaskClass != "knowledge_query" for case in cases)


def test_trace_assertion_reports_behavior_field_failure() -> None:
    case = EvalCase(
        id="wrong_classification",
        input="现在南京是什么天气",
        expectedTaskClass="current_lookup",
        expectedRoute="deterministic",
    )

    with pytest.raises(TraceAssertionError, match="task_class"):
        assert_trace_matches_case(
            case,
            {
                "task_class": "status_query",
                "route": "deterministic",
                "workflow_profile": "provider_status",
                "visible_tools": [],
                "hidden_tools_with_reasons": [],
                "tool_call_counts": {},
                "tool_events": [],
                "final_interrupt_policy": None,
                "approval_events": [],
                "error_class": None,
            },
        )


@pytest.mark.asyncio
async def test_builtin_eval_runner_asserts_traces_not_final_text_only() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)
    results = await run_eval_cases(cases)

    assert len(results) == len(cases)
    assert all(result.passed for result in results), [
        (result.case_id, result.failures) for result in results
    ]
    weather = next(result for result in results if result.case_id == "current_weather_nanjing")
    assert weather.trace["tool_call_counts"] == {"web_search": 1}
    assert weather.trace["workflow_profile"] == "current_lookup"


def test_langsmith_dataset_export_is_optional_without_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)

    assert export_cases_to_langsmith_dataset([load_eval_cases(BUILTIN_CASES_PATH)[0]]) is None


def test_langsmith_dataset_export_uses_structured_trace_assertions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGSMITH_API_KEY", "test-key")
    created_examples: list[dict[str, object]] = []

    class FakeClient:
        def has_dataset(self, *, dataset_name: str) -> bool:
            assert dataset_name == "opendesign-governance-trace-canaries"
            return False

        def create_dataset(self, name: str, *, description: str) -> object:
            assert description
            return SimpleNamespace(id="dataset-1", name=name)

        def create_examples(
            self,
            *,
            dataset_id: str,
            examples: list[dict[str, object]],
        ) -> None:
            assert dataset_id == "dataset-1"
            created_examples.extend(examples)

    case = load_eval_cases(BUILTIN_CASES_PATH)[0]
    result = export_cases_to_langsmith_dataset([case], client=FakeClient())

    assert result == "opendesign-governance-trace-canaries"
    assert created_examples[0]["inputs"] == {"input": case.input}
    outputs = created_examples[0]["outputs"]
    assert isinstance(outputs, dict)
    assert outputs["traceAssertions"]["expectedTaskClass"] == "current_lookup"
