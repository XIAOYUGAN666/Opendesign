"""Offline schema checks and opt-in local source fingerprint for real KB gold."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest
from pypdf import PdfReader

GOLD_DIR = Path(__file__).parent / "knowledge_retrieval"
DOCUMENTS = (
    ("gb55001-2021-gold-v1.json", "KNOWLEDGE_EVAL_PDF", 16, 15),
    ("glulam-handbook-2025-gold-v1.json", "KNOWLEDGE_EVAL_GLULAM_PDF", 11, 10),
)


@pytest.mark.parametrize("filename,env_name,min_cases,min_sources", DOCUMENTS)
def test_gold_is_source_anchored_and_not_misrepresented_as_indexed(
    filename: str, env_name: str, min_cases: int, min_sources: int
) -> None:
    dataset = json.loads((GOLD_DIR / filename).read_text(encoding="utf-8"))
    assert dataset["schema_version"] == "knowledge-retrieval-document-gold-v1"
    assert dataset["status"] == "source_anchors_verified_not_indexed"
    examples = dataset["examples"]
    assert len(examples) >= min_cases
    assert len({case["inputs"]["case_id"] for case in examples}) == len(examples)
    source_count = 0
    for case in examples:
        assert case["inputs"]["question"]
        assert case["outputs"]["answer"]
        source = case["outputs"]["source"]
        if case["outputs"]["answerable"]:
            assert source is not None
            assert any(source.get(key) for key in ("clause", "table", "section", "figure"))
            assert (
                source["pdf_page"] - dataset["document"]["printed_page_offset_for_normative_body"]
                == source["printed_page"]
            )
            source_count += 1
        else:
            assert source is None
    assert source_count >= min_sources
    assert not any(key in dataset["document"] for key in ("local_path", "source_path", "url"))


@pytest.mark.parametrize("filename,env_name,min_cases,min_sources", DOCUMENTS)
def test_operator_supplied_pdf_matches_gold_fingerprint(
    filename: str, env_name: str, min_cases: int, min_sources: int
) -> None:
    raw_path = os.getenv(env_name)
    if not raw_path:
        pytest.skip("No operator-supplied evaluation PDF")
    path = Path(raw_path)
    if not path.is_file():
        pytest.fail("Evaluation PDF unavailable", pytrace=False)
    dataset = json.loads((GOLD_DIR / filename).read_text(encoding="utf-8"))
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    assert digest.hexdigest() == dataset["document"]["sha256"], (
        "Evaluation PDF fingerprint mismatch"
    )
    assert len(PdfReader(path).pages) == dataset["document"]["pdf_page_count"]
