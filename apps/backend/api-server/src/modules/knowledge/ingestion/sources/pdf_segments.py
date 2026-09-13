from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID, uuid5

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError

from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.provider_policy import MINERU_POLICY

_SEGMENT_NAMESPACE = UUID("c46cff99-a049-59f5-aebc-a3209366d15e")
_CHUNK_BYTES = 1024 * 1024


class PdfSegmentError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


def non_pdf_oversize_category(suffix: str, source_size_bytes: int) -> KnowledgeErrorCategory | None:
    if suffix.lower() == ".pdf" or source_size_bytes <= MINERU_POLICY.max_submission_bytes:
        return None
    return KnowledgeErrorCategory.OVERSIZE_REQUIRES_PDF


@dataclass(frozen=True, slots=True)
class SegmentRange:
    core_page_start: int
    core_page_end: int


@dataclass(frozen=True, slots=True)
class PdfSegmentPlan:
    source_sha256: str
    source_size_bytes: int
    page_count: int
    requires_segmentation: bool
    initial_ranges: tuple[SegmentRange, ...]

    def to_bytes(self) -> bytes:
        payload = {
            "initialRanges": [
                {
                    "corePageEnd": item.core_page_end,
                    "corePageStart": item.core_page_start,
                }
                for item in self.initial_ranges
            ],
            "pageCount": self.page_count,
            "requiresSegmentation": self.requires_segmentation,
            "sourceSha256": self.source_sha256,
            "sourceSizeBytes": self.source_size_bytes,
        }
        return (
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        ).encode()


@dataclass(frozen=True, slots=True)
class SourceSegment:
    id: UUID
    core_page_start: int
    core_page_end: int
    submitted_page_start: int
    submitted_page_end: int
    sha256: str
    size_bytes: int
    path: Path

    @property
    def core_pages(self) -> range:
        return range(self.core_page_start, self.core_page_end + 1)

    @property
    def submitted_page_count(self) -> int:
        return self.submitted_page_end - self.submitted_page_start + 1

    @property
    def leading_overlap_pages(self) -> int:
        return self.core_page_start - self.submitted_page_start

    @property
    def trailing_overlap_pages(self) -> int:
        return self.submitted_page_end - self.core_page_end

    def local_page_index(self, original_page_index: int) -> int:
        if not self.submitted_page_start <= original_page_index <= self.submitted_page_end:
            raise ValueError("page is outside the submitted segment")
        return original_page_index - self.submitted_page_start

    def without_path(self) -> tuple[object, ...]:
        values = asdict(self)
        values.pop("path")
        return tuple(values.values())


class PdfSegmenter:
    def __init__(
        self,
        *,
        page_ceiling: int = MINERU_POLICY.max_submission_pages,
        submission_bytes: int = MINERU_POLICY.max_submission_bytes,
        target_bytes: int = MINERU_POLICY.pdf_segment_target_bytes,
        overlap_pages: int = MINERU_POLICY.pdf_overlap_pages,
        max_source_bytes: int = 2_147_483_648,
    ) -> None:
        if (
            page_ceiling < 1
            or submission_bytes < 1
            or target_bytes < 1
            or overlap_pages < 0
            or max_source_bytes < 1
            or page_ceiling <= overlap_pages * 2
        ):
            raise ValueError("invalid PDF segmentation limits")
        self.page_ceiling = page_ceiling
        self.submission_bytes = submission_bytes
        self.target_bytes = target_bytes
        self.overlap_pages = overlap_pages
        self.max_source_bytes = max_source_bytes

    def plan(self, source: Path) -> PdfSegmentPlan:
        try:
            source_size = source.stat().st_size
        except OSError:
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED) from None
        if source_size > self.max_source_bytes:
            raise PdfSegmentError(KnowledgeErrorCategory.SOURCE_EXCEEDS_LOCAL_LIMIT)
        source_sha256 = self._sha256(source)
        reader = self._reader(source)
        page_count = len(reader.pages)
        if page_count < 1:
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED)

        needs_segmentation = source_size > self.submission_bytes or page_count > self.page_ceiling
        core_capacity = self.page_ceiling - self.overlap_pages * 2
        if not needs_segmentation:
            ranges: tuple[SegmentRange, ...] = (SegmentRange(0, page_count - 1),)
        else:
            ranges = tuple(
                SegmentRange(start, min(start + core_capacity - 1, page_count - 1))
                for start in range(0, page_count, core_capacity)
            )
        return PdfSegmentPlan(source_sha256, source_size, page_count, needs_segmentation, ranges)

    def materialize(
        self, source: Path, plan: PdfSegmentPlan, output: Path
    ) -> tuple[SourceSegment, ...]:
        if (
            source.stat().st_size != plan.source_size_bytes
            or self._sha256(source) != plan.source_sha256
        ):
            raise PdfSegmentError(KnowledgeErrorCategory.FILE_CHANGED_DURING_COPY)
        reader = self._reader(source)
        if len(reader.pages) != plan.page_count:
            raise PdfSegmentError(KnowledgeErrorCategory.FILE_CHANGED_DURING_COPY)
        output.mkdir(parents=True, exist_ok=True)
        segments: list[SourceSegment] = []
        for item in plan.initial_ranges:
            segments.extend(
                self._materialize_range(
                    reader,
                    plan,
                    item.core_page_start,
                    item.core_page_end,
                    output,
                )
            )
        return tuple(segments)

    def _materialize_range(
        self,
        reader: PdfReader,
        plan: PdfSegmentPlan,
        core_start: int,
        core_end: int,
        output: Path,
    ) -> list[SourceSegment]:
        submitted_start = max(0, core_start - self.overlap_pages)
        submitted_end = min(plan.page_count - 1, core_end + self.overlap_pages)
        if submitted_end - submitted_start + 1 > self.page_ceiling:
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED)
        segment = self._write_segment(
            reader,
            plan.source_sha256,
            core_start,
            core_end,
            submitted_start,
            submitted_end,
            output,
        )
        if segment.size_bytes <= self.target_bytes:
            return [segment]
        segment.path.unlink(missing_ok=True)
        if core_start == core_end:
            if submitted_start != core_start or submitted_end != core_end:
                compact = self._write_segment(
                    reader,
                    plan.source_sha256,
                    core_start,
                    core_end,
                    core_start,
                    core_end,
                    output,
                )
                if compact.size_bytes <= self.target_bytes:
                    return [compact]
                compact.path.unlink(missing_ok=True)
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SINGLE_PAGE_TOO_LARGE)
        midpoint = (core_start + core_end) // 2
        return self._materialize_range(
            reader, plan, core_start, midpoint, output
        ) + self._materialize_range(reader, plan, midpoint + 1, core_end, output)

    @staticmethod
    def _write_segment(
        reader: PdfReader,
        source_sha256: str,
        core_start: int,
        core_end: int,
        submitted_start: int,
        submitted_end: int,
        output: Path,
    ) -> SourceSegment:
        identity = f"{source_sha256}:{core_start}:{core_end}:{submitted_start}:{submitted_end}"
        segment_id = uuid5(_SEGMENT_NAMESPACE, identity)
        destination = output / f"{segment_id}.pdf"
        partial = output / f".{segment_id}.partial"
        writer = PdfWriter()
        for page_index in range(submitted_start, submitted_end + 1):
            writer.add_page(reader.pages[page_index])
        try:
            with partial.open("xb") as target:
                writer.write(target)
                target.flush()
                os.fsync(target.fileno())
            os.replace(partial, destination)
        except Exception:
            partial.unlink(missing_ok=True)
            raise
        size_bytes = destination.stat().st_size
        sha256 = PdfSegmenter._sha256(destination)
        return SourceSegment(
            segment_id,
            core_start,
            core_end,
            submitted_start,
            submitted_end,
            sha256,
            size_bytes,
            destination,
        )

    @staticmethod
    def _reader(source: Path) -> PdfReader:
        try:
            reader = PdfReader(source, strict=False)
            if reader.is_encrypted and reader.decrypt("") == 0:
                raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED)
            len(reader.pages)
            return reader
        except PdfSegmentError:
            raise
        except (OSError, PyPdfError, ValueError):
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED) from None

    @staticmethod
    def _sha256(source: Path) -> str:
        digest = hashlib.sha256()
        try:
            with source.open("rb") as stream:
                while chunk := stream.read(_CHUNK_BYTES):
                    digest.update(chunk)
        except OSError:
            raise PdfSegmentError(KnowledgeErrorCategory.PDF_SEGMENT_FAILED) from None
        return digest.hexdigest()
