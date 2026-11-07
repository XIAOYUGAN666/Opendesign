from io import BytesIO
from uuid import uuid4

from pypdf import PdfWriter

from src.modules.knowledge.ingestion.stages.coverage import inventory_pdf_pages, source_page_gaps
from src.modules.knowledge.ingestion.stages.normalize import MinerUNormalizer, SegmentRepresentation


def test_source_page_missing_from_parser_is_gap():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    inventory = inventory_pdf_pages(stream.getvalue())
    representation = SegmentRepresentation(
        segment_id="1",
        source_format="content_list",
        source_file="content.json",
        blocks=[{"type": "text", "text": "first", "page_idx": 0}],
        page_map={0: 0, 1: 1},
        core_original_pages=frozenset({0, 1}),
    )
    normalized = MinerUNormalizer(uuid4(), {}).normalize((representation,))
    assert source_page_gaps(inventory, normalized.blocks) == (2,)


def test_inventory_rejects_corrupt_password_and_limits():
    import pytest

    with pytest.raises(ValueError):
        inventory_pdf_pages(b"not a pdf")
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("secret")
    encrypted = BytesIO()
    writer.write(encrypted)
    with pytest.raises(ValueError):
        inventory_pdf_pages(encrypted.getvalue())
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_blank_page(width=100, height=100)
    plain = BytesIO()
    writer.write(plain)
    with pytest.raises(ValueError):
        inventory_pdf_pages(plain.getvalue(), max_pages=1)
    with pytest.raises(ValueError):
        inventory_pdf_pages(plain.getvalue(), max_bytes=1)


def test_parser_page_outside_source_inventory_rejected():
    import pytest

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    representation = SegmentRepresentation(
        segment_id="1",
        source_format="content_list",
        source_file="content.json",
        blocks=[{"type": "text", "text": "invalid", "page_idx": 0}],
        page_map={0: 3},
        core_original_pages=frozenset({3}),
    )
    normalized = MinerUNormalizer(uuid4(), {}).normalize((representation,))
    with pytest.raises(ValueError):
        source_page_gaps(inventory_pdf_pages(stream.getvalue()), normalized.blocks)
