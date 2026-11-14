from __future__ import annotations

import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from typing import BinaryIO, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock, OverlapObservation


def inventory_pdf_pages(
    data: bytes, *, max_bytes: int = 200_000_000, max_pages: int = 10_000
) -> tuple[int, ...]:
    """Inventory physical source pages independently of parser output, one-based."""
    if not data or len(data) > max_bytes:
        raise ValueError("source exceeds inventory budget")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise ValueError("encrypted source is unavailable")
        count = len(reader.pages)
        if not 0 < count <= max_pages:
            raise ValueError("source exceeds page budget")
        return tuple(range(1, count + 1))
    except (PdfReadError, OSError, EOFError) as error:
        raise ValueError("invalid PDF source") from error


def source_page_gaps(
    inventory: tuple[int, ...], blocks: tuple[NormalizedBlock, ...]
) -> tuple[int, ...]:
    """Report pages absent from parsed blocks; normalized indices are zero-based."""
    parsed = {block.page_index + 1 for block in blocks if block.page_index is not None}
    if not parsed <= set(inventory):
        raise ValueError("parsed page outside source inventory")
    return tuple(page for page in inventory if page not in parsed)


def unverified_pdf_page_gaps(source: BinaryIO, missing: tuple[int, ...]) -> tuple[int, ...]:
    """Keep parser gaps unless the original PDF page has no content or annotations."""
    if not missing:
        return ()
    try:
        reader = PdfReader(source, strict=True)
        if reader.is_encrypted:
            return missing
        count = len(reader.pages)
        if count > 10_000:
            return missing
        unverified = []
        for number in missing:
            if not 1 <= number <= count:
                unverified.append(number)
                continue
            page = reader.pages[number - 1]
            if "/Annots" in page:
                unverified.append(number)
                continue
            contents = page.get_contents()
            if contents is not None and contents.get_data():
                unverified.append(number)
        return tuple(unverified)
    except (PdfReadError, OSError, EOFError, ValueError, KeyError, TypeError, NotImplementedError):
        return missing


class CoverageEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_pointer: str
    raw_block_sha256: str
    normalized_block_ids: tuple[UUID, ...]
    chunk_ids: tuple[UUID, ...] = ()
    qdrant_point_ids: tuple[UUID, ...] = ()
    vector_names: tuple[str, ...] = ()
    asset_refs: tuple[str, ...] = ()
    asset_sha256: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    coverage_status: Literal["pending", "complete", "failed"] = "pending"


class CoverageLedger(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = 1
    entries: tuple[CoverageEntry, ...]


def build_initial_coverage(
    blocks: tuple[NormalizedBlock, ...],
    overlap_observations: tuple[OverlapObservation, ...] = (),
) -> CoverageLedger:
    warnings: dict[UUID, list[str]] = {}
    for observation in overlap_observations:
        warnings.setdefault(observation.canonical_block_id, []).append(
            "overlap_non_owner:" + observation.source_pointer
        )
    return CoverageLedger(
        entries=tuple(
            CoverageEntry(
                source_pointer=block.source_pointer,
                raw_block_sha256=block.raw_block_sha256,
                normalized_block_ids=(block.block_id,),
                asset_refs=tuple(item.relative_path for item in block.asset_refs),
                asset_sha256=tuple(item.sha256 for item in block.asset_refs),
                warnings=tuple(warnings.get(block.block_id, ())),
            )
            for block in blocks
        )
    )


def normalized_jsonl(blocks: tuple[NormalizedBlock, ...]) -> bytes:
    return b"".join(
        (
            json.dumps(
                block.model_dump(mode="json"),
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        ).encode()
        for block in blocks
    )


def coverage_json(ledger: CoverageLedger) -> bytes:
    payload = ledger.model_dump(mode="json")
    payload["schemaVersion"] = payload.pop("schema_version")
    return (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    ).encode()


@dataclass(frozen=True, slots=True)
class NormalizationArtifacts:
    normalized_blocks: ArtifactRecord
    coverage: ArtifactRecord
    manifest: ArtifactRecord


class NormalizationArtifactWriter:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def write(
        self,
        ids: ArtifactIds,
        blocks: tuple[NormalizedBlock, ...],
        ledger: CoverageLedger,
    ) -> NormalizationArtifacts:
        normalized = self.store.write_immutable(
            ids,
            PurePosixPath("derived/normalized-blocks.jsonl"),
            BytesIO(normalized_jsonl(blocks)),
        )
        coverage = self.store.write_immutable(
            ids,
            PurePosixPath("manifests/coverage.json"),
            BytesIO(coverage_json(ledger)),
        )
        manifest_payload = {
            "artifacts": [normalized.as_json(), coverage.as_json()],
            "schemaVersion": 1,
        }
        manifest = self.store.write_immutable(
            ids,
            PurePosixPath("manifests/normalization.json"),
            BytesIO(
                (
                    json.dumps(
                        manifest_payload,
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    )
                    + "\n"
                ).encode()
            ),
        )
        return NormalizationArtifacts(normalized, coverage, manifest)
