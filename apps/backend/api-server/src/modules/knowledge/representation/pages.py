"""Bounded PDF rasterization, without forms, scripts, external fetches or inference.

``page_points`` means PDF user space (bottom-left origin, before /Rotate).
Normalized regions use the cropped page's top-left, in their declared clockwise
rotation. The stored affine always maps PDF user space to output pixel space.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from threading import Lock
from typing import Any

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from PIL import Image, ImageDraw, ImageOps
from pypdf import PdfReader

from src.modules.knowledge.artifacts.manifest import GenerationArtifact, generation_artifact
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.ingestion.stages.coverage import inventory_pdf_pages
from src.modules.knowledge.models import SourceRevision
from src.modules.knowledge.representation.images import RASTER_DECODERS
from src.modules.knowledge.representation.types import PageAsset, PageTransform
from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion, SourceLocation
from src.modules.knowledge.retrieval.profile import canonical_json_bytes

# PDFium forbids simultaneous calls even for different documents. Opening,
# geometry, rasterization, coordinate conversion and closing share this mutex.
_PDFIUM_LOCK = Lock()
_SCALE = 1.5
_MAX_PIXELS = 20_000_000


class PageRenderingError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PreparedPdf:
    reference: ArtifactReference
    data: bytes
    pages: tuple[int, ...]
    printed_labels: tuple[str, ...] | None


def region_pixels(region: PageRegion, transform: PageTransform) -> tuple[int, int, int, int]:
    """Conservatively cover a mapped region; reject ambiguous/outside mappings."""
    left, bottom, right, top = transform.crop_box_points
    points = [
        (x, y) for x in (region.bbox[0], region.bbox[2]) for y in (region.bbox[1], region.bbox[3])
    ]
    if region.coordinate_space == "page_points":
        if region.rotation_degrees != 0:
            raise PageRenderingError("region_mapping_unavailable")
        if any(not (left <= x <= right and bottom <= y <= top) for x, y in points):
            raise PageRenderingError("region_mapping_unavailable")
    else:
        maximum = 1 if region.coordinate_space == "normalized_1" else 1000
        normalized = []
        for x, y in points:
            u, v = x / maximum, y / maximum
            if region.rotation_degrees == 90:
                u, v = v, 1 - u
            elif region.rotation_degrees == 180:
                u, v = 1 - u, 1 - v
            elif region.rotation_degrees == 270:
                u, v = 1 - v, u
            normalized.append((left + u * (right - left), top - v * (top - bottom)))
        points = normalized
    a, b, c, d, e, f = transform.page_points_to_pixels
    pixels = [(a * x + c * y + e, b * x + d * y + f) for x, y in points]
    width, height = transform.pixel_size
    bbox = (
        max(0, math.floor(min(x for x, _ in pixels))),
        max(0, math.floor(min(y for _, y in pixels))),
        min(width, math.ceil(max(x for x, _ in pixels))),
        min(height, math.ceil(max(y for _, y in pixels))),
    )
    if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
        raise PageRenderingError("region_mapping_unavailable")
    return bbox


def _page_transform(page: Any, physical_page: int) -> PageTransform:
    width = math.ceil(page.get_width() * _SCALE)
    height = math.ceil(page.get_height() * _SCALE)
    if min(width, height) < 1 or width * height > _MAX_PIXELS:
        raise PageRenderingError("page_render_budget")
    conversion = pdfium.PdfPosConv(page, (0, 0, width, height, 0))
    x0, y0 = conversion.to_page(0, 0)
    x1, y1 = conversion.to_page(width, 0)
    x2, y2 = conversion.to_page(0, height)
    aa, bb = (x1 - x0) / width, (y1 - y0) / width
    cc, dd = (x2 - x0) / height, (y2 - y0) / height
    determinant = aa * dd - bb * cc
    a, b, c, d = dd / determinant, -bb / determinant, -cc / determinant, aa / determinant
    return PageTransform(
        physical_page=physical_page,
        crop_box_points=tuple(page.get_bbox()),
        rotation_degrees=page.get_rotation(),
        pixel_size=(width, height),
        page_points_to_pixels=(a, b, c, d, -a * x0 - c * y0, -b * x0 - d * y0),
    )


class PageRenderer:
    def __init__(self, store: ArtifactStore, *, render_version: str = "page-render-v1") -> None:
        self._store = store
        self._render_version = render_version

    def _source_data(
        self, source: SourceRevision, source_reference: ArtifactReference, *, ids: ArtifactIds
    ) -> bytes:
        if (
            source.source_mime_type != "application/pdf"
            or source_reference.ids != ids
            or source.knowledge_base_id != ids.knowledge_base_id
            or source.document_id != ids.document_id
            or str(source_reference.relative_path) != source.artifact_ref
            or (source_reference.sha256, source_reference.size_bytes)
            != (source.sha256, source.size_bytes)
        ):
            raise PageRenderingError("source_render_unavailable")
        if source_reference.size_bytes > self._store.max_source_bytes:
            raise PageRenderingError("source_render_budget")
        with self._store.open_verified(source_reference) as stream:
            data = stream.read(self._store.max_source_bytes + 1)
        return data

    def validate_locations(
        self,
        source: SourceRevision,
        source_reference: ArtifactReference,
        *,
        ids: ArtifactIds,
        locations: tuple[SourceLocation, ...],
    ) -> tuple[SourceLocation, ...]:
        """Validate declared PDF anchors in the renderer's frame, without artifacts."""
        data = self._source_data(source, source_reference, ids=ids)
        inventory = inventory_pdf_pages(data, max_bytes=self._store.max_source_bytes)
        with _PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
            for location in locations:
                if location.kind != "page":
                    raise PageRenderingError("location_frame_unsupported")
                if location.physical_page not in inventory:
                    raise PageRenderingError("source_page_unavailable")
                page = document[location.physical_page - 1]
                try:
                    transform = _page_transform(page, location.physical_page)
                    if location.region is not None:
                        region_pixels(location.region, transform)
                finally:
                    page.close()
        return locations

    def render_image(self, reference: ArtifactReference) -> GenerationArtifact:
        """Materialize a PNG from a verified standalone raster asset."""
        if reference.size_bytes > self._store.max_source_bytes:
            raise PageRenderingError("visual_render_budget")
        try:
            with (
                self._store.open_verified(reference) as stream,
                Image.open(stream, formats=RASTER_DECODERS) as image,
            ):
                if image.width * image.height > _MAX_PIXELS:
                    raise PageRenderingError("visual_render_budget")
                output = BytesIO()
                with (
                    ImageOps.exif_transpose(image) as oriented,
                    oriented.convert("RGBA" if oriented.has_transparency_data else "RGB") as clean,
                ):
                    clean.info.clear()
                    clean.save(output, format="PNG", optimize=False, compress_level=9)
        except (OSError, ValueError, Image.DecompressionBombError):
            raise PageRenderingError("visual_render_unavailable") from None
        data = output.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        record = self._store.write_immutable(
            reference.ids, PurePosixPath(f"representations/images/{digest}.png"), BytesIO(data)
        )
        return generation_artifact(self._store.reference(reference.ids, record))

    def render_page(
        self,
        source: SourceRevision,
        source_reference: ArtifactReference,
        *,
        ids: ArtifactIds,
        page: int,
        masks: tuple[PageRegion, ...],
    ) -> PageAsset:
        prepared = self.prepare_pdf(source, source_reference, ids=ids)
        return self.render_prepared_page(prepared, page=page, masks=masks)

    def prepare_pdf(
        self, source: SourceRevision, source_reference: ArtifactReference, *, ids: ArtifactIds
    ) -> PreparedPdf:
        data = self._source_data(source, source_reference, ids=ids)
        try:
            inventory = inventory_pdf_pages(data, max_bytes=self._store.max_source_bytes)
            reader = PdfReader(BytesIO(data), strict=True)
            # pypdf synthesizes physical labels without /PageLabels; do not expose those.
            labels = tuple(reader.page_labels) if "/PageLabels" in reader.root_object else None
        except (ValueError, OSError, RuntimeError, EOFError, IndexError):
            raise PageRenderingError("source_render_unavailable") from None
        return PreparedPdf(source_reference, data, inventory, labels)

    def render_prepared_page(
        self, prepared: PreparedPdf, *, page: int, masks: tuple[PageRegion, ...]
    ) -> PageAsset:
        if page < 1 or page > len(prepared.pages):
            raise PageRenderingError("source_page_unavailable")
        try:
            printed = prepared.printed_labels[page - 1] if prepared.printed_labels else None
            with _PDFIUM_LOCK, pdfium.PdfDocument(prepared.data) as document:
                pdf_page = document[page - 1]
                try:
                    width = math.ceil(pdf_page.get_width() * _SCALE)
                    height = math.ceil(pdf_page.get_height() * _SCALE)
                    if min(width, height) < 1 or width * height > _MAX_PIXELS:
                        raise PageRenderingError("page_render_budget")
                    bitmap = pdf_page.render(scale=_SCALE, may_draw_forms=False, draw_annots=False)
                    try:
                        transform = _page_transform(pdf_page, page)
                        image = bitmap.to_pil().convert("RGB")
                    finally:
                        bitmap.close()
                finally:
                    pdf_page.close()
            try:
                draw = ImageDraw.Draw(image)
                for mask in masks:
                    l, t, r, b = region_pixels(mask, transform)
                    # Inclusive outer pixel guards antialiasing at the exact edge.
                    draw.rectangle((max(0, l - 1), max(0, t - 1), r, b), fill="white")
                output = BytesIO()
                image.save(output, format="PNG", optimize=False, compress_level=9)
            finally:
                image.close()
        except PageRenderingError:
            raise
        except (ValueError, OSError, RuntimeError, ZeroDivisionError, EOFError, IndexError):
            raise PageRenderingError("source_render_unavailable") from None
        png = output.getvalue()
        identity = canonical_json_bytes(
            {
                "source_sha256": prepared.reference.sha256,
                "page": page,
                "renderer": self._render_version,
                "masks": [m.model_dump(mode="json") for m in masks],
                "transform": transform.model_dump(mode="json"),
                "image_sha256": hashlib.sha256(png).hexdigest(),
            }
        )
        digest = hashlib.sha256(identity).hexdigest()
        ids = prepared.reference.ids
        record = self._store.write_immutable(
            ids, PurePosixPath(f"representations/pages/{digest}.png"), BytesIO(png)
        )
        return PageAsset(
            reference=generation_artifact(self._store.reference(ids, record)),
            location=PageLocation(kind="page", physical_page=page, printed_label=printed),
            transform=transform,
            masked_block_ids=(),
        )
