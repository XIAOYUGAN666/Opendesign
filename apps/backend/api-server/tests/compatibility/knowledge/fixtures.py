"""Generate disposable synthetic inputs only after live opt-in."""

from __future__ import annotations

import json
from pathlib import Path

MANIFEST_PATH = Path(__file__).parents[2] / "fixtures" / "knowledge" / "fixture-manifest.json"
BODY_LINES = (
    "This synthetic engineering note describes a simply supported steel beam.",
    "The applied service load is 10 kN and the clear span is 6 metres.",
    "All values are fictional and are used only to verify document parsing.",
    "The load cases below must remain available with their original units.",
)
TABLE_ROWS = (
    ("Load case", "Force (kN)", "Span (m)"),
    ("Permanent", "10", "6"),
    ("Variable", "5", "6"),
)


def format_rows():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["formats"]


def ranking_inputs():
    import base64
    import io

    from PIL import Image, ImageDraw

    texts, pictures = [], []
    for color, shape in (("red", "square"), ("blue", "circle"), ("green", "triangle")):
        picture = Image.new("RGB", (256, 256), "white")
        draw = ImageDraw.Draw(picture)
        if shape == "square":
            draw.rectangle((48, 48, 208, 208), fill=color)
        elif shape == "circle":
            draw.ellipse((48, 48, 208, 208), fill=color)
        else:
            draw.polygon(((128, 32), (32, 216), (224, 216)), fill=color)
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG")
        texts.append({"type": "text", "text": f"A {color} {shape} on a white background."})
        pictures.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": "data:image/png;base64,"
                    + base64.b64encode(buffer.getvalue()).decode("ascii")
                },
            }
        )
    return (
        [{"content": [item]} for item in texts]
        + [{"content": [item]} for item in pictures]
        + [{"content": [text, picture]} for text, picture in zip(texts, pictures, strict=True)]
    )


def make_rich_pdf(path: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    document = canvas.Canvas(str(path), pagesize=(612, 792), invariant=1)
    document.setTitle("Synthetic engineering multimodal contract")
    document.setAuthor("Synthetic fixture generator")
    for page in range(1, 4):
        document.setFont("Helvetica", 9)
        document.drawString(48, 760, "SYNTHETIC ENGINEERING - COMPATIBILITY FIXTURE")
        document.drawString(48, 30, f"Fictional values only. Reference section {page}.")
        document.drawRightString(564, 30, str(page))
        document.setFont("Helvetica-Bold", 20)
        document.drawString(
            48, 716, ("Beam diagram", "Load chart", "Calculation and code")[page - 1]
        )
        document.setFont("Helvetica", 11)
        for index, line in enumerate(BODY_LINES):
            document.drawString(48, 680 - 19 * index, line)
        if page in (1, 2):
            picture = Image.new("RGB", (1000, 420), "white")
            draw = ImageDraw.Draw(picture)
            font = ImageFont.load_default(size=28)
            if page == 1:
                draw.rectangle((100, 170, 900, 205), fill="#406080")
                draw.polygon(((130, 210), (90, 265), (170, 265)), fill="gray")
                draw.polygon(((870, 210), (830, 265), (910, 265)), fill="gray")
                draw.line((500, 55, 500, 155), fill="red", width=6)
                draw.polygon(((500, 165), (485, 140), (515, 140)), fill="red")
                draw.text((540, 55), "F = 10 kN", fill="black", font=font)
                draw.text((350, 300), "Span L = 6 m", fill="black", font=font)
            else:
                draw.line((120, 60, 120, 330, 900, 330), fill="black", width=4)
                draw.rectangle((240, 100, 400, 330), fill="#406080")
                draw.rectangle((580, 215, 740, 330), fill="#ad6030")
                for xy, label in (
                    ((285, 60), "10"),
                    ((640, 175), "5"),
                    ((220, 350), "Permanent"),
                    ((585, 350), "Variable"),
                    ((130, 10), "Force (kN)"),
                ):
                    draw.text(xy, label, fill="black", font=font)
            document.drawImage(ImageReader(picture), 48, 360, width=516, height=216.72)
            document.drawString(
                48,
                337,
                f"Figure {page}. Synthetic "
                + ("beam and applied force." if page == 1 else "load comparison."),
            )
            for row_index, row in enumerate(TABLE_ROWS):
                for column_index, value in enumerate(row):
                    x, y = 48 + column_index * 165, 270 - row_index * 28
                    document.rect(x, y, 165, 28)
                    document.drawString(x + 8, y + 9, value)
            document.drawString(
                48, 158, "Note: preserve the figure, caption, table and surrounding context."
            )
        else:
            document.setFont("Times-Italic", 22)
            document.drawCentredString(306, 540, "M = F L / 4 = 15 kN m")
            document.setFont("Helvetica", 11)
            document.drawString(
                48, 495, "Equation 1. Midspan bending moment under a central point load."
            )
            document.setFillColorRGB(0.95, 0.95, 0.95)
            document.rect(48, 330, 516, 120, fill=1, stroke=0)
            document.setFillColorRGB(0, 0, 0)
            document.setFont("Courier", 12)
            for index, line in enumerate(
                (
                    "def moment(force_kn, span_m):",
                    "    return force_kn * span_m / 4",
                    "",
                    "assert moment(10, 6) == 15",
                )
            ):
                document.drawString(64, 420 - 22 * index, line)
            document.setFont("Helvetica", 11)
            document.drawString(
                48, 300, "Listing 1. Reproducible synthetic calculation, not design advice."
            )
            document.drawString(48, 245, "1. Read both the applied force and clear span.")
            document.drawString(
                48, 222, "2. Keep the equation and code as separate traceable boundaries."
            )
            document.drawString(48, 160, "Footnote: no proprietary engineering data is included.")
        document.showPage()
    document.save()
    return path


def make_pdf(path: Path, *, pages: int = 1, oversized: bool = False) -> Path:
    from reportlab.pdfgen import canvas

    document = canvas.Canvas(str(path), pagesize=(612, 792), invariant=1)
    document.setTitle("Synthetic engineering compatibility fixture")
    document.setAuthor("Synthetic fixture generator")
    for index in range(pages):
        document.setFont("Helvetica-Bold", 20)
        document.drawString(48, 720, "Synthetic steel beam assessment")
        document.setFont("Helvetica", 12)
        for line_index, line in enumerate(BODY_LINES):
            document.drawString(48, 675 - line_index * 22, line)
        document.drawString(48, 565, f"The unique source marker on this page is page {index + 1}.")
        for row_index, row in enumerate(TABLE_ROWS):
            for column_index, value in enumerate(row):
                x, y = 48 + column_index * 165, 510 - row_index * 30
                document.rect(x, y, 165, 30)
                document.drawString(x + 8, y + 10, value)
        document.drawString(48, 395, "Calculation: bending moment M = F * L / 4 = 15 kN m.")
        document.drawString(
            48, 367, "Conclusion: retain text, table cells and calculation context together."
        )
        document.showPage()
    document.save()
    if oversized:
        # Valid PDF comments before the final EOF; no images or proprietary source bytes.
        with path.open("r+b") as target:
            target.seek(-6, 2)
            block = b"%" + b"x" * (1024 * 1024 - 2) + b"\n"
            # The endpoint accepts 200,280,132 bytes: MB is not a proven decimal ceiling.
            # Cross both decimal 200 MB and binary 200 MiB for the rejection probe.
            while target.tell() <= 200 * 1024 * 1024:
                target.write(block)
            target.write(b"%%EOF\n")
    return path


def make_format(row, directory: Path) -> Path:
    path = directory / ("synthetic" + row["extension"])
    match row["generator"]:
        case "pdf":
            return make_pdf(path)
        case "image":
            from PIL import Image, ImageDraw, ImageFont

            image = Image.new("RGB", (1800, 1000), "white")
            draw = ImageDraw.Draw(image)
            font = ImageFont.load_default(size=32)
            for index, line in enumerate(("Synthetic steel beam assessment", *BODY_LINES)):
                draw.text((80, 100 + index * 90), line, fill="black", font=font)
            for index, row_values in enumerate(TABLE_ROWS):
                draw.text(
                    (80, 600 + index * 80), "     |     ".join(row_values), fill="black", font=font
                )
            image.save(path)
        case "docx":
            from docx import Document

            document = Document()
            document.core_properties.author = "Synthetic fixture generator"
            document.core_properties.last_modified_by = "Synthetic fixture generator"
            document.add_heading("Synthetic steel beam assessment", 0)
            for line in BODY_LINES:
                document.add_paragraph(line)
            table = document.add_table(rows=0, cols=3)
            table.style = "Table Grid"
            for values in TABLE_ROWS:
                for cell, value in zip(table.add_row().cells, values, strict=True):
                    cell.text = value
            document.save(path)
        case "pptx":
            from pptx import Presentation
            from pptx.util import Inches, Pt

            presentation = Presentation()
            presentation.core_properties.author = "Synthetic fixture generator"
            presentation.core_properties.last_modified_by = "Synthetic fixture generator"
            slide = presentation.slides.add_slide(presentation.slide_layouts[5])
            slide.shapes.title.text = "Synthetic steel beam assessment"
            text = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(2.5))
            text.text_frame.text = "\n".join(BODY_LINES)
            for paragraph in text.text_frame.paragraphs:
                paragraph.font.size = Pt(18)
            table = slide.shapes.add_table(
                3, 3, Inches(0.5), Inches(4.5), Inches(9), Inches(1.5)
            ).table
            for row_index, values in enumerate(TABLE_ROWS):
                for column_index, value in enumerate(values):
                    table.cell(row_index, column_index).text = value
            presentation.save(path)
        case "xlsx":
            from openpyxl import Workbook

            workbook = Workbook()
            workbook.properties.creator = "Synthetic fixture generator"
            workbook.properties.lastModifiedBy = "Synthetic fixture generator"
            sheet = workbook.active
            sheet.append(["Synthetic steel beam assessment"])
            for values in TABLE_ROWS:
                sheet.append(values)
            workbook.save(path)
        case "html":
            path.write_text(
                "<!doctype html><html><head><title>Synthetic fixture</title></head>"
                "<body><h1>Steel beam</h1><p>Synthetic load: 10 kN.</p></body></html>",
                encoding="utf-8",
            )
        case "legacy":
            import hashlib

            raw = (MANIFEST_PATH.parent / "legacy" / path.name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("reviewed legacy fixture digest mismatch")
            path.write_bytes(raw)
        case _:
            raise ValueError("reviewed synthetic Office fixture is not yet available")
    return path
