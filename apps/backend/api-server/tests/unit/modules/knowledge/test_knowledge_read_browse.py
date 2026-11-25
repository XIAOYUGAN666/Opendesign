from uuid import uuid4

import pytest

from src.modules.knowledge.reading import (
    chunk_table_spans,
    matches_location,
    printed_page_candidates,
    table_rows,
)
from src.modules.knowledge.retrieval.contracts import (
    DocumentLocation,
    EvidenceLocator,
    ImageLocation,
    PageLocation,
    PageRegion,
    SheetLocation,
    SlideLocation,
    WebLocation,
)


def test_printed_page_ambiguity_returns_candidates():
    locations = (
        PageLocation(kind="page", physical_page=8, printed_label="1"),
        PageLocation(kind="page", physical_page=3, printed_label="1"),
        PageLocation(kind="page", physical_page=1, printed_label="i"),
        PageLocation(kind="page", physical_page=3, printed_label="1"),
    )
    assert [page.physical_page for page in printed_page_candidates(locations, "1")] == [3, 8]
    assert printed_page_candidates(locations, "2") == ()


REGION = PageRegion(bbox=(1, 2, 3, 4), coordinate_space="page_points")


@pytest.mark.parametrize(
    ("target", "actual", "matches"),
    [
        (
            PageLocation(kind="page", physical_page=6),
            PageLocation(kind="page", physical_page=6, region=REGION),
            True,
        ),
        (
            DocumentLocation(kind="document", paragraph=3),
            DocumentLocation(kind="document", paragraph=4),
            False,
        ),
        (
            SlideLocation(kind="slide", slide_number=2),
            SlideLocation(kind="slide", slide_number=2, object_id="diagram"),
            True,
        ),
        (
            SheetLocation(kind="sheet", sheet_name="载荷", cell_range="B2:C4"),
            SheetLocation(kind="sheet", sheet_name="载荷", cell_range="C4"),
            True,
        ),
        (
            SheetLocation(kind="sheet", sheet_name="载荷", cell_range="B2:C4"),
            SheetLocation(kind="sheet", sheet_name="载荷", cell_range="D4"),
            False,
        ),
        (
            WebLocation(kind="web", fragment="formula"),
            WebLocation(kind="web", fragment="formula"),
            True,
        ),
        (ImageLocation(kind="image"), ImageLocation(kind="image", region=REGION), True),
    ],
)
def test_source_native_location_matching(target, actual, matches):
    assert matches_location(target, actual) is matches


def test_table_rows_preserve_empty_cells_and_row_order():
    source = "<table><tr><th>编号</th><th>值</th></tr><tr><td>01</td><td></td></tr></table>"
    assert table_rows(source, (), "html") == (("编号", "值"), ("01", ""))


def test_chunk_table_spans_follow_canonical_locations_and_clip_to_the_returned_text():
    revision = uuid4()
    locator = EvidenceLocator(
        canonical_revision_id=revision,
        block_id=uuid4(),
        location=PageLocation(kind="page", physical_page=13, printed_label="3"),
    )
    table = (
        "<table><tr><th>类别</th><th>年限</th></tr><tr><td>普通房屋</td><td>50</td></tr></table>"
    )
    introduction = "表 2.2.2-1 房屋建筑设计工作年限\n\n"
    content = introduction + table + "\n\n后续说明"
    start = len(introduction) + table.index("<tr><td>")
    end = len(content)

    (span,) = chunk_table_spans(content, start, end, ((locator, table),))
    assert span.locator == locator
    assert span.start == 0
    assert content[start:end][span.start : span.end] == table[table.index("<tr><td>") :]
    assert chunk_table_spans(content + table, 0, end, ((locator, table),)) == ()
