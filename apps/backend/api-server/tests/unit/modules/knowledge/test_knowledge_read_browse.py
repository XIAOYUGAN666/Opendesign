import pytest

from src.modules.knowledge.reading import matches_location, printed_page_candidates, table_rows
from src.modules.knowledge.retrieval.contracts import (
    DocumentLocation,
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
