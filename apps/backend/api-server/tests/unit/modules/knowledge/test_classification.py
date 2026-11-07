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
def test_canonical_projection_uses_the_complete_classification(case: dict[str, str]) -> None:
    from uuid import uuid4

    from src.modules.knowledge.ingestion.stages.normalize import AssetReference, NormalizedBlock
    from src.modules.knowledge.management import body_view
    from src.modules.knowledge.representation.canonical import canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import PageLocation

    block = NormalizedBlock(
        block_id=uuid4(),
        source_format="content_list_v2",
        source_pointer="item/0",
        type=case["content_type"],
        page_index=0,
        reading_order=0,
        text="complete content",
        asset_refs=(
            AssetReference(
                relative_path="mineru/assets/picture.png", size_bytes=3, sha256="a" * 64
            ),
        ),
        raw_block={"type": case["content_type"]},
        raw_block_sha256="b" * 64,
    )
    canonical = canonical_from_normalized(
        block, location=PageLocation(kind="page", physical_page=1)
    )
    projected = body_view(canonical, document_id=uuid4(), ordinal=0)
    assert projected.content.kind == case["point_kind"]
