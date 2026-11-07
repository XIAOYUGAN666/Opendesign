from io import BytesIO
from zipfile import ZipFile

from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from src.modules.knowledge.representation.html import read_html_source
from src.modules.knowledge.representation.images import read_image_inventory
from src.modules.knowledge.representation.office import read_office_source
from src.modules.knowledge.retrieval.contracts import (
    DocumentLocation,
    ImageLocation,
    SheetLocation,
    SlideLocation,
    WebLocation,
)


def _package(document) -> bytes:
    stream = BytesIO()
    document.save(stream)
    return stream.getvalue()


def test_word_paragraphs_and_tables_follow_original_document_order():
    document = Document()
    document.add_paragraph("测量范围")
    document.add_table(rows=1, cols=2).rows[0].cells[1].text = "8 kN"
    document.add_paragraph("验算结论")

    source = read_office_source(_package(document), family="word")

    assert [item.kind for item in source.items] == ["text", "table", "text"]
    assert source.items[0].location == DocumentLocation(kind="document", paragraph=1)
    assert source.items[1].details["rows"] == [["", "8 kN"]]
    assert source.items[2].location == DocumentLocation(kind="document", paragraph=2)


def test_slide_objects_and_notes_keep_slide_order_and_independent_locations():
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
    shape.text = "节点构造"
    slide.notes_slide.notes_text_frame.text = "仅用于合成测试的备注"

    source = read_office_source(_package(deck), family="slides")

    shape_item, note = source.items
    assert shape_item.location == SlideLocation(
        kind="slide", slide_number=1, object_id=str(shape.shape_id)
    )
    assert shape_item.text == "节点构造"
    assert note.text == "仅用于合成测试的备注"
    assert note.location != shape_item.location
    assert note.details["role"] == "speaker_notes"


def test_spreadsheet_preserves_sheet_cell_formula_and_cached_value():
    workbook = Workbook()
    workbook.active.title = "载荷"
    workbook.active["B2"] = "=2+3"
    workbook.create_sheet("校核")["B2"] = "独立工作表"
    raw = BytesIO()
    with ZipFile(BytesIO(_package(workbook))) as original, ZipFile(raw, "w") as package:
        for name in original.namelist():
            data = original.read(name)
            if name == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<f>2+3</f><v></v>", b"<f>2+3</f><v>5</v>")
            package.writestr(name, data)

    source = read_office_source(raw.getvalue(), family="spreadsheet")

    formula, label = source.items
    assert formula.location == SheetLocation(kind="sheet", sheet_name="载荷", cell_range="B2")
    assert formula.kind == "formula"
    assert formula.text == "=2+3"
    assert formula.details["cached_value"] == 5
    assert label.location == SheetLocation(kind="sheet", sheet_name="校核", cell_range="B2")
    assert label.text == "独立工作表"


def test_html_uses_source_anchor_and_never_consumes_active_content():
    source = read_html_source(
        b'<html><head><script src="https://test.invalid/x">script text</script></head>'
        b'<body><section id="design"><h2>Load &amp; span</h2>'
        b'<p>10 kN <a href="https://test.invalid/?private=1">reference</a></p>'
        b'<iframe src="https://test.invalid">iframe text</iframe>'
        b'<img src="https://test.invalid/image.png">'
        b'<p id="duplicated">First</p><p id="duplicated">Second</p>'
        b"</section></body></html>"
    )

    assert [item.text for item in source.items] == [
        "Load & span",
        "10 kN reference",
        "First",
        "Second",
    ]
    assert source.items[0].location == WebLocation(kind="web", fragment="design")
    assert source.items[1].location == WebLocation(kind="web", fragment="design")
    assert source.items[2].location == WebLocation(kind="web")
    assert source.items[3].location == WebLocation(kind="web")
    assert "html_unresolved_image" in source.gaps
    assert "test.invalid" not in repr(source)


def test_gif_marks_frames_beyond_the_verified_visual_view_as_a_coverage_gap():
    image = Image.new("RGB", (8, 8), "red")
    next_frame = Image.new("RGB", (8, 8), "blue")
    raw = BytesIO()
    image.save(raw, "GIF", save_all=True, append_images=[next_frame], duration=100)

    inventory = read_image_inventory(raw.getvalue())

    assert inventory.status == "partial"
    assert inventory.objects[0].location == ImageLocation(kind="image")
    assert inventory.gaps == ("animated_image_frames_unmapped",)
