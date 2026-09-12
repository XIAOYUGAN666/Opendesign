from __future__ import annotations

import pytest

from src.modules.knowledge.provider_policy import MINERU_POLICY


@pytest.mark.parametrize(
    "filename",
    [
        "fixture.pdf",
        "fixture.PNG",
        "fixture.jpg",
        "fixture.JPEG",
        "fixture.jp2",
        "fixture.webp",
        "fixture.gif",
        "fixture.bmp",
        "fixture.doc",
        "fixture.docx",
        "fixture.ppt",
        "fixture.pptx",
        "fixture.html",
        "fixture.htm",
        "fixture.xls",
        "fixture.xlsx",
    ],
)
def test_policy_accepts_each_planned_precision_candidate(filename: str) -> None:
    assert MINERU_POLICY.accepts_filename(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "fixture.exe",
        "fixture",
        ".pdf",
    ],
)
def test_policy_rejects_conditional_and_ambiguous_candidates(filename: str) -> None:
    assert not MINERU_POLICY.accepts_filename(filename)


def test_policy_retains_the_planned_candidate_limits() -> None:
    assert MINERU_POLICY.max_submission_bytes == 200_000_000
    assert MINERU_POLICY.max_submission_pages == 200
    assert MINERU_POLICY.max_batch_files == 20
    assert MINERU_POLICY.pdf_segment_target_bytes == 180 * 1024 * 1024
    assert MINERU_POLICY.pdf_overlap_pages == 2


@pytest.mark.parametrize(
    ("source_bytes", "page_count", "expected"),
    [
        (200_000_000, 200, False),
        (200_000_001, 200, True),
        (200_000_000, 201, True),
        (200_000_001, 201, True),
    ],
)
def test_pdf_segmentation_is_required_at_provider_overflow(
    source_bytes: int,
    page_count: int,
    expected: bool,
) -> None:
    assert (
        MINERU_POLICY.requires_pdf_segmentation(
            source_bytes=source_bytes,
            page_count=page_count,
        )
        is expected
    )


@pytest.mark.parametrize(("file_count", "expected"), [(1, True), (20, True), (21, False)])
def test_policy_enforces_provider_batch_limit(file_count: int, expected: bool) -> None:
    assert MINERU_POLICY.accepts_batch_size(file_count) is expected


@pytest.mark.parametrize(
    ("source_bytes", "page_count"),
    [(-1, 1), (1, -1), (0, 1), (1, 0)],
)
def test_policy_rejects_negative_measurements(
    source_bytes: int,
    page_count: int,
) -> None:
    with pytest.raises(ValueError):
        MINERU_POLICY.requires_pdf_segmentation(
            source_bytes=source_bytes,
            page_count=page_count,
        )


@pytest.mark.parametrize("file_count", [-1, 0])
def test_policy_rejects_empty_or_invalid_batches(file_count: int) -> None:
    with pytest.raises(ValueError):
        MINERU_POLICY.accepts_batch_size(file_count)


def test_archive_and_vector_budgets_are_explicit_and_bounded() -> None:
    from src.modules.knowledge.provider_policy import ARCHIVE_POLICY, QDRANT_WRITE_POLICY

    assert ARCHIVE_POLICY.max_entries == 4096
    assert ARCHIVE_POLICY.max_single_entry_bytes == 536_870_912
    assert ARCHIVE_POLICY.max_total_expanded_bytes == 4_294_967_296
    assert ARCHIVE_POLICY.max_path_depth == 32
    assert ARCHIVE_POLICY.max_compression_ratio == 374
    assert QDRANT_WRITE_POLICY.max_point_json_bytes == 131_072
    assert QDRANT_WRITE_POLICY.max_request_json_bytes == 8_388_608
    assert QDRANT_WRITE_POLICY.max_batch_points == 64
    assert QDRANT_WRITE_POLICY.max_parallel_writes == 2
