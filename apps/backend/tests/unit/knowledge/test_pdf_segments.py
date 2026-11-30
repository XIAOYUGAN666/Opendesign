from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.pdf_segments import (
    PdfSegmenter,
    PdfSegmentError,
    non_pdf_oversize_category,
)
from src.modules.knowledge.provider_policy import MINERU_POLICY


def _pdf(path: Path, pages: int, *, payload_bytes: int = 0) -> Path:
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(width=612, height=792)
        if payload_bytes:
            stream = DecodedStreamObject()
            stream.set_data(b"q\n" + b" " * payload_bytes + b"\nQ")
            page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as target:
        writer.write(target)
    return path


@pytest.mark.parametrize(
    ("page_count", "expected_segments"),
    [(200, 1), (201, 2), (401, 3), (600, 4), (601, 4)],
)
def test_page_segments_have_exact_core_ownership_and_bounded_overlap(
    tmp_path: Path, page_count: int, expected_segments: int
) -> None:
    source = _pdf(tmp_path / f"{page_count}.pdf", page_count)
    segmenter = PdfSegmenter()
    plan = segmenter.plan(source)
    segments = segmenter.materialize(source, plan, tmp_path / "segments")

    assert len(segments) == expected_segments
    assert [page for item in segments for page in item.core_pages] == list(range(page_count))
    assert all(item.submitted_page_count <= MINERU_POLICY.max_submission_pages for item in segments)
    assert all(item.leading_overlap_pages <= 2 for item in segments)
    assert all(item.trailing_overlap_pages <= 2 for item in segments)
    assert all(item.local_page_index(item.core_page_start) >= 0 for item in segments)
    assert all(
        item.sha256 == hashlib.sha256(item.path.read_bytes()).hexdigest() for item in segments
    )

    repeated = segmenter.materialize(source, plan, tmp_path / "segments-again")
    assert [item.without_path() for item in repeated] == [item.without_path() for item in segments]
    assert plan.to_bytes() == segmenter.plan(source).to_bytes()


def test_adaptive_bisection_respects_byte_target(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "large-pages.pdf", 4, payload_bytes=1_500)
    segmenter = PdfSegmenter(target_bytes=2_500, overlap_pages=0)
    plan = segmenter.plan(source)
    segments = segmenter.materialize(source, plan, tmp_path / "segments")
    assert len(segments) > 1
    assert [page for item in segments for page in item.core_pages] == [0, 1, 2, 3]
    assert all(item.size_bytes <= 2_500 for item in segments)


def test_byte_only_and_combined_provider_limits_are_explicit_in_the_plan(tmp_path: Path) -> None:
    byte_only = _pdf(tmp_path / "byte-only.pdf", 2, payload_bytes=1_000)
    byte_plan = PdfSegmenter(
        page_ceiling=3,
        submission_bytes=1_000,
        target_bytes=10_000,
        overlap_pages=0,
    ).plan(byte_only)
    assert byte_plan.requires_segmentation is True
    assert byte_plan.page_count == 2

    both = _pdf(tmp_path / "both.pdf", 4, payload_bytes=1_000)
    both_plan = PdfSegmenter(
        page_ceiling=3,
        submission_bytes=1_000,
        target_bytes=10_000,
        overlap_pages=0,
    ).plan(both)
    assert both_plan.requires_segmentation is True
    assert [(item.core_page_start, item.core_page_end) for item in both_plan.initial_ranges] == [
        (0, 2),
        (3, 3),
    ]


def test_encrypted_unreadable_single_page_and_local_limit_fail_safely(tmp_path: Path) -> None:
    encrypted = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    writer.encrypt("secret")
    with encrypted.open("wb") as target:
        writer.write(target)
    with pytest.raises(PdfSegmentError) as encrypted_error:
        PdfSegmenter().plan(encrypted)
    assert encrypted_error.value.category is KnowledgeErrorCategory.PDF_SEGMENT_FAILED

    unreadable = tmp_path / "unreadable.pdf"
    unreadable.write_bytes(b"%PDF-broken")
    with pytest.raises(PdfSegmentError) as unreadable_error:
        PdfSegmenter().plan(unreadable)
    assert unreadable_error.value.category is KnowledgeErrorCategory.PDF_SEGMENT_FAILED

    single = _pdf(tmp_path / "single.pdf", 1, payload_bytes=2_000)
    plan = PdfSegmenter(target_bytes=1_000).plan(single)
    with pytest.raises(PdfSegmentError) as single_error:
        PdfSegmenter(target_bytes=1_000).materialize(single, plan, tmp_path / "single-out")
    assert single_error.value.category is KnowledgeErrorCategory.PDF_SINGLE_PAGE_TOO_LARGE

    with pytest.raises(PdfSegmentError) as local_limit_error:
        PdfSegmenter(max_source_bytes=single.stat().st_size - 1).plan(single)
    assert local_limit_error.value.category is KnowledgeErrorCategory.SOURCE_EXCEEDS_LOCAL_LIMIT


@pytest.mark.parametrize("suffix", [".doc", ".docx", ".ppt", ".xlsx", ".png", ".gif"])
def test_oversized_non_pdf_requires_a_pdf_without_binary_rewrite(suffix: str) -> None:
    assert (
        non_pdf_oversize_category(suffix, MINERU_POLICY.max_submission_bytes + 1)
        is KnowledgeErrorCategory.OVERSIZE_REQUIRES_PDF
    )
    assert non_pdf_oversize_category(suffix, MINERU_POLICY.max_submission_bytes) is None
