from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium

from src.modules.knowledge.artifacts.store import _filesystem_path

_CHUNK_BYTES = 1024 * 1024


class PdfVisualError(RuntimeError):
    """A PDF page cannot be represented within fixed source-visual policy."""


@dataclass(frozen=True, slots=True)
class SourcePageVisual:
    page_index: int
    source_sha256: str
    width: int
    height: int
    sha256: str
    data: bytes = field(repr=False)


class SourcePageVisualRenderer:
    """Render original PDF pages, not MinerU's lossy interpretation of them."""

    def __init__(
        self,
        *,
        scale: float = 1.5,
        max_pages: int = 600,
        max_pixels_per_page: int = 12_000_000,
        max_bytes_per_page: int = 8 * 1024 * 1024,
        max_total_bytes: int = 512 * 1024 * 1024,
    ) -> None:
        if (
            scale <= 0
            or max_pages < 1
            or max_pixels_per_page < 1
            or max_bytes_per_page < 1
            or max_total_bytes < 1
        ):
            raise ValueError("invalid source-visual policy")
        self.scale = scale
        self.max_pages = max_pages
        self.max_pixels_per_page = max_pixels_per_page
        self.max_bytes_per_page = max_bytes_per_page
        self.max_total_bytes = max_total_bytes

    def render_all(
        self, source: Path, *, source_sha256: str, page_count: int
    ) -> tuple[SourcePageVisual, ...]:
        if page_count < 1 or page_count > self.max_pages or len(source_sha256) != 64:
            raise PdfVisualError("source-page count or hash is outside policy")
        if self._sha256(source) != source_sha256:
            raise PdfVisualError("original PDF bytes changed")
        document = None
        try:
            document = pdfium.PdfDocument(str(_filesystem_path(source)))
            if len(document) != page_count:
                raise PdfVisualError("original PDF page count changed")
            visuals: list[SourcePageVisual] = []
            total_bytes = 0
            for page_index in range(page_count):
                page = document[page_index]
                try:
                    page_width, page_height = page.get_size()
                    width = round(page_width * self.scale)
                    height = round(page_height * self.scale)
                    if width < 1 or height < 1 or width * height > self.max_pixels_per_page:
                        raise PdfVisualError("source page exceeds pixel policy")
                    bitmap = page.render(scale=self.scale)
                    try:
                        image = bitmap.to_pil()
                        stream = BytesIO()
                        image.save(stream, format="PNG")
                        data = stream.getvalue()
                    finally:
                        bitmap.close()
                finally:
                    page.close()
                total_bytes += len(data)
                if len(data) > self.max_bytes_per_page or total_bytes > self.max_total_bytes:
                    raise PdfVisualError("source page exceeds storage policy")
                visuals.append(
                    SourcePageVisual(
                        page_index,
                        source_sha256,
                        width,
                        height,
                        hashlib.sha256(data).hexdigest(),
                        data,
                    )
                )
            if self._sha256(source) != source_sha256:
                raise PdfVisualError("original PDF bytes changed during rendering")
            return tuple(visuals)
        except PdfVisualError:
            raise
        except Exception:  # noqa: BLE001 -- PDFium may contain raw path/parse detail.
            raise PdfVisualError("original PDF page rendering failed") from None
        finally:
            if document is not None:
                document.close()

    @staticmethod
    def _sha256(source: Path) -> str:
        digest = hashlib.sha256()
        try:
            with _filesystem_path(source).open("rb") as stream:
                while chunk := stream.read(_CHUNK_BYTES):
                    digest.update(chunk)
        except OSError:
            raise PdfVisualError("original PDF cannot be verified") from None
        return digest.hexdigest()
