from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from pypdf import PdfReader


@dataclass(frozen=True, slots=True)
class ConversionResult:
    kind: str
    thumbnail_path: Path | None = None
    extracted_text_path: Path | None = None
    page_count: int | None = None
    char_count: int | None = None


def convert_image(original_path: Path, thumbnail_path: Path) -> ConversionResult:
    if original_path.resolve() == thumbnail_path.resolve():
        raise ValueError("thumbnail path cannot be the same path as original")
    thumbnail_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(original_path) as image:
        image.thumbnail((256, 256))
        thumbnail = image.copy()
        if thumbnail.mode == "P":
            thumbnail = thumbnail.convert("RGBA" if "transparency" in image.info else "RGB")
        elif thumbnail.mode not in {"RGB", "RGBA", "L", "LA"}:
            thumbnail = thumbnail.convert("RGBA" if "A" in thumbnail.mode else "RGB")
        thumbnail.save(thumbnail_path, format="PNG")
    return ConversionResult(kind="image", thumbnail_path=thumbnail_path)


def convert_text(original_path: Path, *, max_chars: int) -> ConversionResult:
    content = original_path.read_text(encoding="utf-8")
    if len(content) > max_chars:
        raise ValueError("text attachment too long")
    extracted_path = original_path.parent / "extracted.txt"
    extracted_path.write_text(content, encoding="utf-8")
    return ConversionResult(
        kind="text",
        extracted_text_path=extracted_path,
        char_count=len(content),
    )


def convert_pdf(original_path: Path, *, max_pages: int, max_chars: int) -> ConversionResult:
    reader = PdfReader(str(original_path))
    page_count = len(reader.pages)
    if page_count > max_pages:
        raise ValueError("pdf attachment has too many pages")
    parts: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text:
            parts.append(f"[page {index}]\n{text}")
    content = "\n\n".join(parts).strip()
    if not content:
        raise ValueError("pdf attachment has no extractable text")
    if len(content) > max_chars:
        raise ValueError("pdf extracted text too long")
    extracted_path = original_path.parent / "extracted.txt"
    extracted_path.write_text(content, encoding="utf-8")
    return ConversionResult(
        kind="pdf",
        extracted_text_path=extracted_path,
        page_count=page_count,
        char_count=len(content),
    )
