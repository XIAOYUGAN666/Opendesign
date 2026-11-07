"""Actual MinerU artifact/source loading, shared by canonical intake consumers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory, SourceKind
from src.modules.knowledge.ingestion.checkpoints import CheckpointArtifact, IngestionCheckpoint
from src.modules.knowledge.ingestion.errors import PipelineStageFailure
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    SegmentRepresentation,
    SourceFormat,
)
from src.modules.knowledge.integrations.mineru import SourceSegmentInput
from src.modules.knowledge.representation.formats import format_for_name

if TYPE_CHECKING:
    from src.modules.knowledge.ingestion.pipeline import PipelineJob


class MinerUSourceLoader:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def load_prepared_artifacts(self, job: PipelineJob) -> tuple[ArtifactReference, ...]:
        """Retain measured source metadata and PDF segmentation provenance."""
        ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.candidate_canonical_id)
        records = self._initial_records(ids, job.checkpoint_json)
        result = []
        for record in records.values():
            reference = ArtifactReference(
                ids, PurePosixPath(record.relative_path), record.size_bytes, record.sha256
            )
            with self.store.open_verified(reference):
                pass
            result.append(reference)
        return tuple(result)

    def load_files(self, job: PipelineJob) -> tuple[SourceSegmentInput, ...]:
        try:
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.candidate_canonical_id)
            records = self._initial_records(ids, job.checkpoint_json)
            segment_record = records.get("derived/source-segments.json")
            if segment_record is not None:
                metadata = json.loads(self._read(ids, segment_record))
                raw_segments = metadata.get("segments") if isinstance(metadata, dict) else None
                if not isinstance(raw_segments, list) or not raw_segments:
                    raise ValueError("source segment manifest is empty")
                segments: list[SourceSegmentInput] = []
                for value in raw_segments:
                    if not isinstance(value, dict):
                        raise TypeError("source segment is invalid")
                    relative_path = value.get("artifact")
                    data_id = value.get("id")
                    if not isinstance(relative_path, str) or not isinstance(data_id, str):
                        raise TypeError("source segment identity is invalid")
                    record = records.get(relative_path)
                    if (
                        record is None
                        or value.get("sizeBytes") != record.size_bytes
                        or value.get("sha256") != record.sha256
                    ):
                        raise ValueError("source segment evidence mismatch")
                    source_path = self.store.verified_path(
                        ArtifactReference(
                            ids,
                            PurePosixPath(record.relative_path),
                            record.size_bytes,
                            record.sha256,
                        )
                    )
                    segments.append(
                        SourceSegmentInput(
                            source_path,
                            data_id,
                        )
                    )
                return tuple(segments)
            sources = tuple(
                record for name, record in records.items() if name.startswith("source/original")
            )
            if len(sources) != 1:
                raise ValueError("source artifact identity is ambiguous")
            source = sources[0]
            capability = format_for_name(source.relative_path)
            if capability is None:
                raise ValueError("unsupported verified source format")
            source_path = self.store.verified_path(
                ArtifactReference(
                    ids, PurePosixPath(source.relative_path), source.size_bytes, source.sha256
                )
            )
            return (
                SourceSegmentInput(
                    source_path,
                    source.sha256[:32],
                    ("html" if capability.parser_route == "MinerU-HTML" else "vlm"),
                ),
            )
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def load_page_ownership(
        self, job: PipelineJob
    ) -> dict[str, tuple[dict[int, int], frozenset[int]]]:
        try:
            if "artifactManifestSha256" not in job.checkpoint_json:
                return {}
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.candidate_canonical_id)
            records = self._initial_records(ids, job.checkpoint_json)
            metadata_record = records.get("derived/source-segments.json")
            if metadata_record is None:
                return {}
            payload = json.loads(self._read(ids, metadata_record))
            raw_segments = payload.get("segments") if isinstance(payload, dict) else None
            if not isinstance(raw_segments, list):
                raise TypeError("source segment ownership is invalid")
            ownership: dict[str, tuple[dict[int, int], frozenset[int]]] = {}
            for segment in raw_segments:
                if not isinstance(segment, dict) or not isinstance(segment.get("id"), str):
                    raise TypeError("source segment identity is invalid")
                raw_page_map = segment.get("pageMap")
                if not isinstance(raw_page_map, list) or not raw_page_map:
                    raise TypeError("source segment page map is invalid")
                page_map: dict[int, int] = {}
                core_pages: set[int] = set()
                for row in raw_page_map:
                    if not isinstance(row, dict):
                        raise TypeError("source segment page row is invalid")
                    local = row.get("localPageIndex")
                    original = row.get("originalPageIndex")
                    core_owner = row.get("coreOwner")
                    if (
                        not isinstance(local, int)
                        or isinstance(local, bool)
                        or not isinstance(original, int)
                        or isinstance(original, bool)
                        or not isinstance(core_owner, bool)
                        or local in page_map
                    ):
                        raise TypeError("source segment page identity is invalid")
                    page_map[local] = original
                    if core_owner:
                        core_pages.add(original)
                segment_id = segment["id"]
                if segment_id in ownership:
                    raise ValueError("source segment ownership is duplicated")
                ownership[segment_id] = (page_map, frozenset(core_pages))
            return ownership
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _initial_records(
        self, ids: ArtifactIds, checkpoint_json: dict[str, object]
    ) -> dict[str, CheckpointArtifact]:
        expected_sha = checkpoint_json.get("artifactManifestSha256")
        if not isinstance(expected_sha, str) or len(expected_sha) != 64:
            raise ValueError("source artifact manifest checkpoint is invalid")
        data, _ = self.store.read_manifest(
            ids, PurePosixPath("manifests/artifacts.json"), expected_sha, max_bytes=16_000_000
        )
        payload = json.loads(data)
        raw_records = payload.get("artifacts") if isinstance(payload, dict) else None
        if not isinstance(raw_records, list):
            raise TypeError("source artifact manifest is invalid")
        records: dict[str, CheckpointArtifact] = {}
        for value in raw_records:
            if not isinstance(value, dict):
                raise TypeError("source artifact record is invalid")
            record = CheckpointArtifact(
                relative_path=str(value["relativePath"]),
                size_bytes=int(value["sizeBytes"]),
                sha256=str(value["sha256"]),
            )
            if record.relative_path in records:
                raise ValueError("source artifact record is duplicated")
            records[record.relative_path] = record
        return records

    def _read(self, ids: ArtifactIds, artifact: CheckpointArtifact) -> bytes:
        reference = ArtifactReference(
            ids,
            PurePosixPath(artifact.relative_path),
            artifact.size_bytes,
            artifact.sha256,
        )
        with self.store.open_verified(reference) as source:
            return source.read()


@dataclass(frozen=True, slots=True)
class MinerUNormalizationInputs:
    representations: tuple[SegmentRepresentation, ...]
    assets: dict[str, AssetReference]


def _content_list_blocks(
    payload: object,
    filename: str,
    *,
    page_layout: bool = True,
) -> tuple[list[dict[str, object]], SourceFormat]:
    if not isinstance(payload, list) or not payload:
        raise TypeError("MinerU content list is invalid")
    if all(isinstance(item, dict) for item in payload):
        return list(payload), (
            "content_list_v2" if "content_list_v2" in filename else "content_list"
        )
    if not all(isinstance(page, list) for page in payload):
        raise TypeError("MinerU content list is invalid")
    blocks: list[dict[str, object]] = []
    for page_index, page in enumerate(payload):
        if not all(isinstance(item, dict) for item in page):
            raise TypeError("MinerU content list page is invalid")
        for item in page:
            block = dict(item)
            if page_layout:
                block.setdefault("page_idx", page_index)
            blocks.append(block)
    if not blocks:
        raise TypeError("MinerU content list is empty")
    return blocks, "content_list_v2"


def _middle_table_bbox(block: object, page: dict[str, object]) -> tuple[float, ...] | None:
    if not isinstance(block, dict):
        return None
    bbox = block.get("bbox")
    size = page.get("page_size")
    if (
        not isinstance(bbox, list)
        or len(bbox) != 4
        or not all(isinstance(value, (int, float)) for value in bbox)
        or not isinstance(size, list)
        or len(size) != 2
        or not all(isinstance(value, (int, float)) and value > 0 for value in size)
    ):
        return None
    return tuple(float(value) * 1000 / float(size[index % 2]) for index, value in enumerate(bbox))


def _matching_table_ordinal(
    blocks: list[dict[str, object]], page_index: int, bbox: tuple[float, ...] | None
) -> int | None:
    return _matching_block_ordinal(blocks, page_index, bbox, {"table"})


def _matching_block_ordinal(
    blocks: list[dict[str, object]],
    page_index: int,
    bbox: tuple[float, ...] | None,
    allowed_types: set[str],
) -> int | None:
    if bbox is None:
        return None
    matches = []
    for ordinal, block in enumerate(blocks):
        raw_bbox = block.get("bbox")
        if (
            block.get("type") in allowed_types
            and block.get("page_idx", block.get("page_index")) == page_index
            and isinstance(raw_bbox, list)
            and len(raw_bbox) == 4
            and all(
                isinstance(value, (int, float)) and abs(float(value) - expected) <= 2
                for value, expected in zip(raw_bbox, bbox, strict=True)
            )
        ):
            matches.append(ordinal)
    return matches[0] if len(matches) == 1 else None


def _table_merge_owner_ordinals(blocks: list[dict[str, object]], middle: object) -> dict[int, int]:
    if not isinstance(middle, dict) or not isinstance(middle.get("pdf_info"), list):
        raise TypeError("MinerU middle document is invalid")
    pages: dict[int, dict[str, object]] = {}
    for page in middle["pdf_info"]:
        if not isinstance(page, dict) or not isinstance(page.get("page_idx"), int):
            raise TypeError("MinerU middle page is invalid")
        page_index = page["page_idx"]
        if page_index in pages:
            raise ValueError("MinerU middle page is duplicated")
        pages[page_index] = page
    owners: dict[int, int] = {}
    for page_index in sorted(pages):
        if page_index < 1 or page_index - 1 not in pages:
            continue
        current_page = pages[page_index]
        previous_page = pages[page_index - 1]
        current_paras = current_page.get("para_blocks")
        previous_paras = previous_page.get("para_blocks")
        if (
            not isinstance(current_paras, list)
            or not current_paras
            or not isinstance(previous_paras, list)
            or not previous_paras
        ):
            continue
        current_table = current_paras[0]
        previous_table = previous_paras[-1]
        if (
            not isinstance(current_table, dict)
            or current_table.get("type") != "table"
            or not isinstance(previous_table, dict)
            or previous_table.get("type") != "table"
        ):
            continue
        children = current_table.get("blocks")
        if (
            not isinstance(children, list)
            or not children
            or not any(
                isinstance(child, dict) and child.get("type") == "table_body" for child in children
            )
            or not all(
                isinstance(child, dict)
                and child.get("lines_deleted") is True
                and child.get("lines") == []
                for child in children
            )
        ):
            continue
        continuation_ordinal = _matching_table_ordinal(
            blocks, page_index, _middle_table_bbox(current_table, current_page)
        )
        previous_ordinal = _matching_table_ordinal(
            blocks, page_index - 1, _middle_table_bbox(previous_table, previous_page)
        )
        if continuation_ordinal is None or previous_ordinal is None:
            continue
        owners[continuation_ordinal] = owners.get(previous_ordinal, previous_ordinal)
    return owners


def _text_merge_owner_ordinals(blocks: list[dict[str, object]], middle: object) -> dict[int, int]:
    if not isinstance(middle, dict) or not isinstance(middle.get("pdf_info"), list):
        raise TypeError("MinerU middle document is invalid")
    pages: dict[int, dict[str, object]] = {}
    for page in middle["pdf_info"]:
        if not isinstance(page, dict) or not isinstance(page.get("page_idx"), int):
            raise TypeError("MinerU middle page is invalid")
        page_index = page["page_idx"]
        if page_index in pages:
            raise ValueError("MinerU middle page is duplicated")
        pages[page_index] = page
    owners: dict[int, int] = {}
    for page_index in sorted(pages):
        if page_index < 1 or page_index - 1 not in pages:
            continue
        current_page = pages[page_index]
        previous_page = pages[page_index - 1]
        current_paras = current_page.get("para_blocks")
        previous_paras = previous_page.get("para_blocks")
        if (
            not isinstance(current_paras, list)
            or not current_paras
            or not isinstance(previous_paras, list)
            or not previous_paras
        ):
            continue
        current_text = current_paras[0]
        previous_text = previous_paras[-1]
        if (
            not isinstance(current_text, dict)
            or current_text.get("type") != "text"
            or current_text.get("lines_deleted") is not True
            or current_text.get("lines") != []
            or not isinstance(previous_text, dict)
            or previous_text.get("type") != "text"
            or not _has_cross_page_text_span(previous_text)
        ):
            continue
        continuation_ordinal = _matching_block_ordinal(
            blocks,
            page_index,
            _middle_table_bbox(current_text, current_page),
            {"text", "paragraph"},
        )
        previous_ordinal = _matching_block_ordinal(
            blocks,
            page_index - 1,
            _middle_table_bbox(previous_text, previous_page),
            {"text", "paragraph"},
        )
        if continuation_ordinal is None or previous_ordinal is None:
            continue
        owners[continuation_ordinal] = owners.get(previous_ordinal, previous_ordinal)
    return owners


def _has_cross_page_text_span(block: dict[str, object]) -> bool:
    lines = block.get("lines")
    return isinstance(lines, list) and any(
        isinstance(line, dict)
        and isinstance(line.get("spans"), list)
        and any(
            isinstance(span, dict) and span.get("cross_page") is True and bool(span.get("content"))
            for span in line["spans"]
        )
        for line in lines
    )


class MinerUArtifactLoader:
    def __init__(
        self,
        store: ArtifactStore,
        source_loader: MinerUSourceLoader | None = None,
    ) -> None:
        self.store = store
        self.source_loader = source_loader or MinerUSourceLoader(store)

    def load(self, job: PipelineJob, checkpoint: IngestionCheckpoint) -> MinerUNormalizationInputs:
        try:
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.candidate_canonical_id)
            capability = format_for_name(job.display_name)
            html_source = capability is not None and capability.family == "html"
            page_ownership = self.source_loader.load_page_ownership(job)
            assets: dict[str, AssetReference] = {}
            middle_by_segment: dict[str, object] = {}
            for artifact in checkpoint.artifacts:
                path = PurePosixPath(artifact.relative_path)
                parts = path.parts
                filename = path.name.casefold()
                if (
                    len(parts) >= 4
                    and parts[0] == "mineru"
                    and parts[2] == "extracted"
                    and (
                        filename.endswith("_middle.json")
                        or filename in {"middle.json", "layout.json"}
                    )
                ):
                    if parts[1] in middle_by_segment:
                        raise ValueError("MinerU middle document is ambiguous across a segment")
                    middle_by_segment[parts[1]] = json.loads(self._read(ids, artifact))
                if "extracted" not in parts:
                    continue
                extracted_index = parts.index("extracted")
                relative = PurePosixPath(*parts[extracted_index + 1 :])
                if relative.suffix.casefold() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    continue
                reference = AssetReference(
                    relative_path=artifact.relative_path,
                    size_bytes=artifact.size_bytes,
                    sha256=artifact.sha256,
                )
                key = str(relative)
                previous = assets.get(key)
                if previous is not None and previous != reference:
                    raise ValueError("MinerU asset reference is ambiguous across segments")
                self._read(ids, artifact)
                assets[key] = reference

            representations: list[SegmentRepresentation] = []
            for artifact in checkpoint.artifacts:
                path = PurePosixPath(artifact.relative_path)
                parts = path.parts
                if len(parts) < 4 or parts[0] != "mineru" or parts[2] != "extracted":
                    continue
                filename = path.name.casefold()
                if not (
                    filename.endswith(("_content_list.json", "_content_list_v2.json"))
                    or filename in {"content_list.json", "content_list_v2.json"}
                ):
                    continue
                payload = json.loads(self._read(ids, artifact))
                blocks, source_format = _content_list_blocks(
                    payload, filename, page_layout=not html_source
                )
                pages = {
                    page
                    for item in blocks
                    for page in (item.get("page_idx", item.get("page_index")),)
                    if isinstance(page, int)
                }
                segment_id = parts[1]
                ownership = page_ownership.get(segment_id)
                if page_ownership and ownership is None:
                    raise ValueError("MinerU segment has no source page ownership")
                page_map, core_pages = (
                    ownership
                    if ownership is not None
                    else ({page: page for page in pages}, frozenset(pages))
                )
                if not pages.issubset(page_map):
                    raise ValueError("MinerU block page is absent from source page ownership")
                representations.append(
                    SegmentRepresentation(
                        segment_id=segment_id,
                        source_format=source_format,
                        source_file=str(PurePosixPath(*parts[3:])),
                        blocks=blocks,
                        page_map=page_map,
                        core_original_pages=core_pages,
                        table_merge_owner_ordinals=(
                            _table_merge_owner_ordinals(blocks, middle_by_segment[segment_id])
                            if segment_id in middle_by_segment
                            else {}
                        ),
                        text_merge_owner_ordinals=(
                            _text_merge_owner_ordinals(blocks, middle_by_segment[segment_id])
                            if segment_id in middle_by_segment
                            else {}
                        ),
                    )
                )
            if not representations and (job.source_kind == SourceKind.WEB_PAGE or html_source):
                markdown_records = tuple(
                    artifact
                    for artifact in checkpoint.artifacts
                    if PurePosixPath(artifact.relative_path).name.casefold() == "full.md"
                    and PurePosixPath(artifact.relative_path).parts[:1] == ("mineru",)
                )
                if len(markdown_records) != 1:
                    raise ValueError("MinerU webpage markdown identity is ambiguous")
                markdown_path = PurePosixPath(markdown_records[0].relative_path)
                markdown = self._read(ids, markdown_records[0]).decode("utf-8").strip()
                if not markdown:
                    raise ValueError("MinerU webpage markdown is empty")
                representations.append(
                    SegmentRepresentation(
                        segment_id=markdown_path.parts[1],
                        source_format="derived",
                        source_file="full.md",
                        blocks=[{"type": "text", "markdown": markdown}],
                        page_map={},
                        core_original_pages=frozenset(),
                    )
                )
            if not representations:
                raise ValueError("MinerU normalization input is missing")
            return MinerUNormalizationInputs(tuple(representations), assets)
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _read(self, ids: ArtifactIds, artifact: CheckpointArtifact) -> bytes:
        reference = ArtifactReference(
            ids,
            PurePosixPath(artifact.relative_path),
            artifact.size_bytes,
            artifact.sha256,
        )
        with self.store.open_verified(reference) as source:
            return source.read()
