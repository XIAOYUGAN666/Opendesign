from __future__ import annotations

from pathlib import Path

import yaml


def test_mainline_context_first_eval_case_is_registered() -> None:
    cases = yaml.safe_load(Path("app/evals/cases.yaml").read_text(encoding="utf-8"))
    case = next(item for item in cases if item["id"] == "mainline_context_first_artifact")
    must_not_include = case["expected"]["must_not_include"]

    assert "assumptions" in case["expected"]["must_include"]
    assert "".join(("software", "_read")) in must_not_include
    assert "Tool\u0020Runtime\u0020State" in must_not_include
