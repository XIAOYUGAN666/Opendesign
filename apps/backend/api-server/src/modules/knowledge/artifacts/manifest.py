from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, BinaryIO, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.modules.knowledge.ingestion.chunking.registry import ChunkingPlan
from src.modules.knowledge.ingestion.compilation.contracts import CompilationPlan
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentPlan
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile, canonical_json_bytes

if TYPE_CHECKING:
    from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore

from src.modules.knowledge.artifacts.path_policy import validate_relative_path
from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState

_CHUNK_BYTES = 1024 * 1024


class PrivateArtifactModel(BaseModel):
    """Bounded private contents; defensive copies keep frozen snapshots immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    def model_copy(self, *, update: Mapping[str, Any] | None = None, deep: bool = False) -> Self:
        return type(self).model_validate(self.model_dump() | dict(update or {}))

    def model_post_init(self, __context: Any, /) -> None:
        for name, value in self.__dict__.items():
            object.__setattr__(self, name, _snapshot_value(value))

    def __getattribute__(self, name: str) -> Any:
        value = super().__getattribute__(name)
        if not name.startswith("_") and name in type(self).model_fields:
            return _snapshot_value(value)
        return value

    def __repr_args__(self) -> list[tuple[str | None, Any]]:
        return [("private", "redacted")]

    @model_validator(mode="after")
    def private_byte_budget(self) -> PrivateArtifactModel:
        if len(canonical_json_bytes(self.model_dump(mode="json"))) > 8_000_000:
            raise ValueError("private artifact exceeds byte budget")
        return self

    def to_bytes(self) -> bytes:
        # Revalidation also prevents model_copy(update=...) bypassing invariants.
        value = type(self).model_validate(self.model_dump(mode="json"))
        data = canonical_json_bytes(value.model_dump(mode="json"))
        if len(data) > 8_000_000:
            raise ValueError("private artifact exceeds byte budget")
        return data

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.to_bytes()).hexdigest()


def _snapshot_value(value: Any) -> Any:
    # Nested private models already defend their mutable fields. The remaining
    # listed models contain only frozen scalar fields. Copying these recursively
    # on every partition receipt access scales with the entire staged index.
    if isinstance(
        value,
        (PrivateArtifactModel, GenerationArtifact, GenerationSource, RepresentationProfile, UUID),
    ):
        return value
    if isinstance(value, tuple):
        return tuple(_snapshot_value(item) for item in value)
    return copy.deepcopy(value)


class GenerationSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_revision_id: UUID
    canonical_revision_id: UUID


class GenerationArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    relative_path: str = Field(max_length=2048, repr=False)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0, le=2_147_483_648)

    @field_validator("relative_path")
    @classmethod
    def valid_path(cls, value: str) -> str:
        validate_relative_path(value)
        return value


def generation_artifact(reference: ArtifactReference) -> GenerationArtifact:
    """The single conversion from a measured runtime reference to a scoped record."""
    return GenerationArtifact(
        knowledge_base_id=reference.ids.knowledge_base_id,
        document_id=reference.ids.document_id,
        version_id=reference.ids.version_id,
        relative_path=str(reference.relative_path),
        sha256=reference.sha256,
        size_bytes=reference.size_bytes,
    )


class SourceObject(PrivateArtifactModel):
    object_key: str = Field(min_length=1, max_length=512)
    location: SourceLocation


SourceInventoryStatus = Literal["verified", "partial", "unknown"]


class SourceInventory(PrivateArtifactModel):
    objects: tuple[SourceObject, ...] = Field(max_length=100_000)
    status: SourceInventoryStatus
    gaps: tuple[str, ...] = Field(max_length=10_000)

    @model_validator(mode="after")
    def validate_inventory(self) -> SourceInventory:
        if len({item.object_key for item in self.objects}) != len(self.objects):
            raise ValueError("duplicate inventory object")
        if self.status == "verified" and not self.objects:
            raise ValueError("verified inventory must identify source objects")
        if (self.status == "verified" and self.gaps) or (
            self.status != "verified" and not self.gaps
        ):
            raise ValueError("inventory status must describe gaps")
        if any(not gap or len(gap) > 512 for gap in self.gaps):
            raise ValueError("invalid inventory gap")
        return self


class CanonicalBlockRecord(PrivateArtifactModel):
    block_id: UUID
    location: SourceLocation
    body: GenerationArtifact


class CanonicalManifest(PrivateArtifactModel):
    schema_version: Literal[1] = 1
    canonical_revision_id: UUID
    source_revision_id: UUID
    parser_version: str = Field(min_length=1, max_length=255)
    normalizer_version: str = Field(min_length=1, max_length=255)
    chunking: ChunkingPlan | None = Field(default=None, exclude_if=lambda value: value is None)
    enrichment: EnrichmentPlan | None = Field(default=None, exclude_if=lambda value: value is None)
    compilation: CompilationPlan | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    parent_canonical_revision_id: UUID | None = None
    mutation_id: UUID | None = None
    source: GenerationArtifact
    inventory: SourceInventory
    blocks: tuple[CanonicalBlockRecord, ...] = Field(max_length=100_000)
    artifacts: tuple[GenerationArtifact, ...] = Field(max_length=200_000)

    @model_validator(mode="after")
    def validate_closure(self) -> CanonicalManifest:
        if self.parent_canonical_revision_id == self.canonical_revision_id:
            raise ValueError("canonical parent cycle")
        if len({item.block_id for item in self.blocks}) != len(self.blocks):
            raise ValueError("duplicate canonical block")
        artifacts = self.artifacts
        by_path = {item.relative_path: item for item in artifacts}
        seen: set[str] = set()
        for ref in artifacts:
            validate_relative_path(ref.relative_path, seen=seen)
            if (ref.knowledge_base_id, ref.document_id, ref.version_id) != (
                self.source.knowledge_base_id,
                self.source.document_id,
                self.canonical_revision_id,
            ):
                raise ValueError("canonical artifact scope mismatch")
            if ref.relative_path == "manifests/canonical.json":
                raise ValueError("canonical manifest cannot reference itself")
        if not self.source.relative_path.startswith("source/"):
            raise ValueError("canonical source role mismatch")
        if by_path.get(self.source.relative_path) != self.source:
            raise ValueError("canonical source is unlisted")
        for block in self.blocks:
            if by_path.get(block.body.relative_path) != block.body:
                raise ValueError("canonical body is unlisted")
            if block.body.relative_path != f"canonical/blocks/{block.block_id}.json":
                raise ValueError("canonical body address mismatch")
        declared_bodies = {block.body.relative_path for block in self.blocks}
        if {path for path in by_path if path.startswith("canonical/")} != declared_bodies:
            raise ValueError("canonical body closure mismatch")
        return self


class GenerationMemberVisibility(PrivateArtifactModel):
    canonical_revision_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    base_state: KnowledgeBaseState
    document_state: DocumentState
    enabled: bool
    document_revision: int = Field(ge=1)
    visibility_operation_id: UUID | None = None
    deletion_job_id: UUID | None = None

    @property
    def index_eligible(self) -> bool:
        return (
            self.base_state == "active"
            and self.enabled
            and self.document_state in {"active", "processing", "failed"}
        )

    @property
    def visibility_key(self) -> tuple[str, bool, str]:
        # Attempt transitions do not revoke an already accepted valid head.
        state = (
            "available"
            if self.document_state in {"active", "processing", "failed"}
            else self.document_state
        )
        return str(self.base_state), self.enabled, str(state)


def validate_generation_members(
    canonical_ids: tuple[UUID, ...],
    members: tuple[GenerationMemberVisibility, ...],
    indexed: tuple[UUID, ...],
) -> None:
    if (
        len({m.canonical_revision_id for m in members}) != len(members)
        or {m.canonical_revision_id for m in members} != set(canonical_ids)
        or len({m.document_id for m in members}) != len(members)
    ):
        raise ValueError("generation visibility must cover each full member exactly")
    if len(set(indexed)) != len(indexed) or set(indexed) != {
        m.canonical_revision_id for m in members if m.index_eligible
    }:
        raise ValueError("generation indexed subset must equal eligible members")
    if any(
        not m.index_eligible and m.visibility_operation_id is None and m.deletion_job_id is None
        for m in members
    ):
        raise ValueError("ineligible generation member requires a lifecycle journal proof")


class GenerationManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    generation_id: UUID
    index_layout: Literal["document-revisions-v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    profile: RepresentationProfile
    high_water_mark: int = Field(ge=0)
    canonical_revisions: tuple[GenerationSource, ...]
    member_visibility: tuple[GenerationMemberVisibility, ...]
    indexed_canonical_revision_ids: tuple[UUID, ...]
    membership_operation_id: UUID | None = None
    coverage: Literal["complete", "partial"]
    coverage_gaps: tuple[str, ...] = ()
    asset_refs: tuple[GenerationArtifact, ...]

    @model_validator(mode="after")
    def validate_manifest(self) -> GenerationManifest:
        if not self.canonical_revisions and self.membership_operation_id is None:
            raise ValueError("empty catalog requires an explicit membership operation")
        validate_generation_members(
            tuple(x.canonical_revision_id for x in self.canonical_revisions),
            self.member_visibility,
            self.indexed_canonical_revision_ids,
        )
        if len({x.canonical_revision_id for x in self.canonical_revisions}) != len(
            self.canonical_revisions
        ):
            raise ValueError("duplicate canonical revision")
        if len({x.source_revision_id for x in self.canonical_revisions}) != len(
            self.canonical_revisions
        ):
            raise ValueError("multiple canonical revisions for one source")
        if self.coverage == "partial" and not self.coverage_gaps:
            raise ValueError("partial coverage must identify gaps")
        if self.coverage == "complete" and self.coverage_gaps:
            raise ValueError("complete coverage cannot contain gaps")
        owners = {
            (m.knowledge_base_id, m.document_id, m.canonical_revision_id)
            for m in self.member_visibility
        }
        for ref in self.asset_refs:
            validate_relative_path(PurePosixPath(ref.relative_path))
            if (ref.knowledge_base_id, ref.document_id, ref.version_id) not in owners:
                raise ValueError("generation asset escaped member ownership")
        if len(set(self.asset_refs)) != len(self.asset_refs):
            raise ValueError("duplicate asset reference")
        return self

    @property
    def sha256(self) -> str:
        value = json.dumps(
            self.model_dump(mode="json"), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(value.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ArtifactRecord:
    relative_path: PurePosixPath
    media_type: str
    source_stage: str
    size_bytes: int
    sha256: str

    def __post_init__(self) -> None:
        validate_relative_path(self.relative_path)
        if self.size_bytes < 0 or len(self.sha256) != 64:
            raise ValueError("invalid artifact measurement")

    @classmethod
    def from_stream(
        cls,
        relative_path: PurePosixPath,
        media_type: str,
        source_stage: str,
        source: BinaryIO,
    ) -> ArtifactRecord:
        digest = hashlib.sha256()
        size = 0
        while chunk := source.read(_CHUNK_BYTES):
            digest.update(chunk)
            size += len(chunk)
        return cls(relative_path, media_type, source_stage, size, digest.hexdigest())

    def as_json(self) -> dict[str, object]:
        value = asdict(self)
        value["relativePath"] = str(value.pop("relative_path"))
        value["mediaType"] = value.pop("media_type")
        value["sourceStage"] = value.pop("source_stage")
        value["sizeBytes"] = value.pop("size_bytes")
        return value


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    artifacts: tuple[ArtifactRecord, ...]
    schema_version: int = 1

    def to_bytes(self) -> bytes:
        payload = {
            "artifacts": [
                item.as_json()
                for item in sorted(self.artifacts, key=lambda item: str(item.relative_path))
            ],
            "schemaVersion": self.schema_version,
        }
        return (
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        ).encode()

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.to_bytes()).hexdigest()


def _read_manifest(
    store: ArtifactStore, ids: ArtifactIds, name: str, expected_sha256: str
) -> tuple[ArtifactRecord, ...]:
    from src.modules.knowledge.artifacts.store import (
        _filesystem_path,
        _require_private_regular_file,
    )

    root = store.version_root(ids)
    path = root / "manifests" / name
    _require_private_regular_file(root, path)
    with _filesystem_path(path).open("rb") as source:
        data = source.read(8_000_001)
    if len(data) > 8_000_000 or hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("publication manifest integrity failed")
    payload = json.loads(data)
    if (
        not isinstance(payload, dict)
        or set(payload) != {"artifacts", "schemaVersion"}
        or payload["schemaVersion"] != 1
    ):
        raise ValueError("invalid publication manifest")
    rows = payload["artifacts"]
    if not isinstance(rows, list):
        raise TypeError("invalid publication records")
    records = tuple(
        ArtifactRecord(
            PurePosixPath(row["relativePath"]),
            row["mediaType"],
            row["sourceStage"],
            row["sizeBytes"],
            row["sha256"],
        )
        for row in rows
    )
    if len({record.relative_path for record in records}) != len(records):
        raise ValueError("duplicate publication record")
    return records


def read_publication_manifest(
    store: ArtifactStore, ids: ArtifactIds, expected_sha256: str
) -> tuple[ArtifactRecord, ...]:
    return _read_manifest(store, ids, "publication.json", expected_sha256)


def write_publication_manifest(
    store: ArtifactStore,
    ids: ArtifactIds,
    source_manifest_sha256: str,
    records: tuple[ArtifactRecord, ...],
) -> ArtifactRecord:
    """Bind complete current artifacts without overwriting the intake manifest."""
    initial = _read_manifest(store, ids, "artifacts.json", source_manifest_sha256)
    by_path = {record.relative_path: record for record in initial}
    for record in records:
        prior = by_path.setdefault(record.relative_path, record)
        if prior.sha256 != record.sha256 or prior.size_bytes != record.size_bytes:
            raise ValueError("artifact ownership changed before publication")
    for record in by_path.values():
        with store.open_verified(store.reference(ids, record)) as source:
            source.read(1)
    from io import BytesIO

    return store.write_immutable(
        ids,
        PurePosixPath("manifests/publication.json"),
        BytesIO(ArtifactManifest(tuple(by_path.values())).to_bytes()),
    )
