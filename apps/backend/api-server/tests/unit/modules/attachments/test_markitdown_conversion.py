from io import BytesIO

import pytest
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from reportlab.pdfgen.canvas import Canvas

from src.modules.attachments.extraction import extract_document


@pytest.mark.parametrize("kind", ["docx", "pptx", "xlsx", "xls", "epub", "pdf", "html"])
def test_real_conversion_matrix(kind):
    stream = BytesIO()
    marker = "attachment-known-value-314159"
    if kind == "docx":
        document = Document()
        document.add_paragraph(marker + " 结构说明")
        document.save(stream)
    elif kind == "pptx":
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[1])
        slide.shapes.title.text = marker + " 结构说明"
        presentation.save(stream)
    elif kind == "xlsx":
        workbook = Workbook()
        workbook.active.append([marker, "结构说明", 314159])
        workbook.save(stream)
    elif kind == "xls":
        import xlwt

        workbook = xlwt.Workbook()
        sheet = workbook.add_sheet("结构")
        sheet.write(0, 0, marker)
        sheet.write(0, 1, "结构说明")
        workbook.save(stream)
    elif kind == "epub":
        from zipfile import ZipFile

        with ZipFile(stream, "w") as archive:
            archive.writestr("mimetype", "application/epub+zip")
            archive.writestr(
                "META-INF/container.xml",
                '<container><rootfiles><rootfile full-path="content.opf"/></rootfiles></container>',
            )
            archive.writestr(
                "content.opf",
                '<package xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>结构说明</dc:title></metadata><manifest><item id="chapter" href="chapter.html"/></manifest><spine><itemref idref="chapter"/></spine></package>',
            )
            archive.writestr("chapter.html", f"<h1>{marker}</h1><p>结构说明</p>")
    elif kind == "pdf":
        canvas = Canvas(stream)
        canvas.drawString(50, 700, marker)
        canvas.save()
    else:
        stream.write(f"<h1>{marker}</h1><p>结构说明</p>".encode())
    stream.seek(0)
    text = extract_document(stream, filename=f"known.{kind}", mime_type="application/octet-stream")
    assert marker in text
    if kind != "pdf":
        assert "结构说明" in text


def test_images_and_arbitrary_archives_are_not_document_text():
    from src.modules.attachments.exceptions import ExtractionFailed

    with pytest.raises(ExtractionFailed):
        extract_document(
            BytesIO(b"no image conversion"), filename="image.png", mime_type="image/png"
        )


def test_mixed_pdf_does_not_claim_ocr_and_workbook_does_not_recalculate():
    from PIL import Image, ImageDraw
    from reportlab.lib.utils import ImageReader

    image = Image.new("RGB", (500, 80), "white")
    ImageDraw.Draw(image).text((5, 5), "SCANNED-ONLY-91827", fill="black")
    stream = BytesIO()
    canvas = Canvas(stream, invariant=1)
    canvas.drawString(50, 700, "DIGITAL-PAGE-314159")
    canvas.showPage()
    canvas.drawImage(ImageReader(image), 50, 500)
    canvas.save()
    stream.seek(0)
    text = extract_document(stream, filename="mixed.pdf", mime_type="application/pdf")
    assert "DIGITAL-PAGE-314159" in text
    assert "SCANNED-ONLY-91827" not in text

    workbook = Workbook()
    workbook.active.append(["FORMULA-NOT-RECALCULATED", "=314159+271828"])
    original = BytesIO()
    workbook.save(original)
    original.seek(0)
    text = extract_document(original, filename="formula.xlsx", mime_type="application/octet-stream")
    assert "FORMULA-NOT-RECALCULATED" in text
    assert "585987" not in text
