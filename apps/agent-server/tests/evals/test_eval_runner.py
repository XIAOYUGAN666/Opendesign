from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.evals.assertions import EvalAssertionError
from app.evals.runner import (
    BUILTIN_CASES_PATH,
    EvalCase,
    assert_eval_output,
    evaluate_outputs,
    export_cases_to_langsmith_dataset,
    load_eval_cases,
)


def test_loads_builtin_mainline_eval_cases() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)

    ids = {case.id for case in cases}
    assert ids == {"mainline_context_first_artifact"}
    assert "assumptions" in cases[0].expected.must_include


def test_mainline_output_assertion_reports_missing_required_field() -> None:
    case = EvalCase(
        id="missing_artifact_field",
        input="draft a plan",
        expected={"must_include": ["known_facts"]},
    )

    with pytest.raises(EvalAssertionError, match="known_facts"):
        assert_eval_output(case, "assumptions: []")


def test_mainline_output_assertion_rejects_forbidden_text() -> None:
    token = "".join(("software", "_read"))
    case = EvalCase(
        id="legacy_term",
        input="draft a plan",
        expected={"must_not_include": [token]},
    )

    with pytest.raises(EvalAssertionError, match=token):
        assert_eval_output(case, f"route: {token}")


def test_evaluate_outputs_returns_case_results() -> None:
    case = EvalCase(
        id="artifact",
        input="draft a plan",
        expected={"must_include": ["known_facts"]},
    )

    results = evaluate_outputs([case], {"artifact": "known_facts: []"})

    assert len(results) == 1
    assert results[0].passed


def test_langsmith_dataset_export_is_optional_without_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGCHAIN_API_KEY", raising=False)

    assert export_cases_to_langsmith_dataset([load_eval_cases(BUILTIN_CASES_PATH)[0]]) is None


def test_langsmith_dataset_export_uses_mainline_expectations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGSMITH_API_KEY", "test-key")
    created_examples: list[dict[str, object]] = []

    class FakeClient:
        def has_dataset(self, *, dataset_name: str) -> bool:
            assert dataset_name == "opendesign-mainline-local-canaries"
            return False

        def create_dataset(self, name: str, *, description: str) -> object:
            assert "mainline" in description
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

    assert result == "opendesign-mainline-local-canaries"
    assert created_examples[0]["inputs"] == {"input": case.input}
    outputs = created_examples[0]["outputs"]
    assert isinstance(outputs, dict)
    assert outputs["expected"]["must_include"][0] == "known_facts"
