from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.evals.assertions import assert_output_matches_case, output_failures

BUILTIN_CASES_PATH = Path(__file__).with_name("cases.yaml")
LANGSMITH_DATASET_NAME = "opendesign-mainline-local-canaries"


class ExpectedOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    must_include: list[str] = Field(default_factory=list)
    must_not_include: list[str] = Field(default_factory=list)


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    input: str
    expected: ExpectedOutput = Field(default_factory=ExpectedOutput)


class EvalResult(BaseModel):
    case_id: str
    passed: bool
    failures: list[str] = Field(default_factory=list)


def load_eval_cases(path: Path = BUILTIN_CASES_PATH) -> list[EvalCase]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if not isinstance(raw, list):
        raise ValueError("Mainline eval cases must be a YAML list")
    return [EvalCase.model_validate(item) for item in raw]


def evaluate_outputs(
    cases: list[EvalCase],
    outputs_by_case_id: dict[str, Any],
) -> list[EvalResult]:
    results: list[EvalResult] = []
    for case in cases:
        output = outputs_by_case_id.get(case.id, "")
        failures = output_failures(case, output)
        results.append(
            EvalResult(
                case_id=case.id,
                passed=not failures,
                failures=failures,
            )
        )
    return results


def export_cases_to_langsmith_dataset(
    cases: list[EvalCase],
    *,
    dataset_name: str = LANGSMITH_DATASET_NAME,
    client: Any | None = None,
) -> str | None:
    if not (os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY")):
        return None

    if client is None:
        from langsmith import Client

        client = Client()

    dataset = _get_or_create_dataset(client, dataset_name)
    client.create_examples(
        dataset_id=dataset.id,
        examples=[
            {
                "inputs": {"input": case.input},
                "outputs": {"expected": case.expected.model_dump(mode="json")},
                "metadata": {"case_id": case.id, "source": "opendesign-mainline-local"},
            }
            for case in cases
        ],
    )
    return str(dataset.name)


def assert_eval_output(case: EvalCase, output: Any) -> None:
    assert_output_matches_case(case, output)


def _get_or_create_dataset(client: Any, dataset_name: str) -> Any:
    if client.has_dataset(dataset_name=dataset_name):
        return client.read_dataset(dataset_name=dataset_name)
    return client.create_dataset(
        dataset_name,
        description="OpenDesign LangChain OSS mainline local canaries.",
    )
