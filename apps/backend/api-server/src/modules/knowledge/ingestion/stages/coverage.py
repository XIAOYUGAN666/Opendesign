from __future__ import annotations

import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock, OverlapObservation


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
