from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path

import pytest

_CASES = json.loads(
    (
        Path(__file__).resolve().parents[3] / "fixtures/knowledge/mineru-content-types.json"
    ).read_text(encoding="utf-8")
)["cases"]


@pytest.mark.parametrize("case", _CASES, ids=lambda case: case["content_type"])
def test_classification_covers_qualified_types(case: dict[str, str]) -> None:
    name = "src.modules.knowledge.classification"
    assert importlib.util.find_spec(name) is not None, "new classification owner is missing"
    module = importlib.import_module(name)
    result = module.classify_content(case["content_type"], output_format="content_list_v2")
    assert result.value == case["point_kind"]


def test_current_mapping_fixture_has_sixteen_types_and_seven_categories() -> None:
    assert len({case["content_type"] for case in _CASES}) == 16
    assert {case["point_kind"] for case in _CASES} == {
        "text_chunk",
        "image",
        "chart",
        "table",
        "formula",
        "code",
        "auxiliary",
    }


@pytest.mark.parametrize("case", _CASES, ids=lambda case: case["content_type"])
def test_indexing_uses_the_complete_classification(case: dict[str, str]) -> None:
    from src.modules.knowledge.ingestion.stages.indexing import _point_kind

    assert _point_kind(case["content_type"]).value == case["point_kind"]
