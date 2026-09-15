from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from pypdf import PdfWriter

from src.modules.knowledge.ingestion.sources.pdf_visual import (
    PdfVisualError,
    SourcePageVisualRenderer,
)


def _pdf(path: Path, page_count: int) -> tuple[str, int]:
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=120, height=140)
    with path.open("wb") as stream:
        writer.write(stream)
    return hashlib.sha256(path.read_bytes()).hexdigest(), page_count


def test_source_page_renderer_preserves_pdf_page_identity_and_png_hash(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source_sha, page_count = _pdf(source, 2)
    renderer = SourcePageVisualRenderer(scale=1.5)

    visuals = renderer.render_all(source, source_sha256=source_sha, page_count=page_count)

    assert tuple(item.page_index for item in visuals) == (0, 1)
    assert all(item.source_sha256 == source_sha for item in visuals)
    assert all(item.data.startswith(b"\x89PNG\r\n\x1a\n") for item in visuals)
    assert all(hashlib.sha256(item.data).hexdigest() == item.sha256 for item in visuals)
    assert all(item.width == 180 and item.height == 210 for item in visuals)


def test_source_page_renderer_fails_closed_on_source_change_or_budget(tmp_path: Path) -> None:
    source = tmp_path / "source.pdf"
    source_sha, page_count = _pdf(source, 2)

    with pytest.raises(PdfVisualError):
        SourcePageVisualRenderer().render_all(
            source, source_sha256="0" * 64, page_count=page_count
        )
    with pytest.raises(PdfVisualError):
        SourcePageVisualRenderer(max_pages=1).render_all(
            source, source_sha256=source_sha, page_count=page_count
        )
