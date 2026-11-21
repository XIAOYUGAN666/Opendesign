from __future__ import annotations

from math import isfinite
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.modules.knowledge.artifacts.manifest import GenerationArtifact, PrivateArtifactModel
from src.modules.knowledge.ingestion.stages.normalize import AssetReference, NormalizedBlock
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile, canonical_json_bytes


class CanonicalBody(PrivateArtifactModel):
    block: NormalizedBlock = Field(repr=False)
    location: SourceLocation
    revision: int = Field(ge=1)
    enabled: bool
    deleted: bool
    origin: Literal["parsed", "edited", "manual"]
    mutation_id: UUID | None = None
    prior_canonical_revision_id: UUID | None = None
    prior_block_id: UUID | None = None
    source_semantic_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    replacement_visual: AssetReference | None = None
    declared_locations: tuple[SourceLocation, ...] = Field(default=(), max_length=1000)
    source_group_pixels_current: bool = True

    @property
    def source_pixels_current(self) -> bool:
        return (
            self.replacement_visual is None
            and self.source_group_pixels_current
            and self.source_semantic_sha256 == self.block.semantic_content().sha256
        )

    @model_validator(mode="after")
    def valid_body(self) -> CanonicalBody:
        if self.block.parent_block_id == self.block.block_id:
            raise ValueError("canonical block parent cycle")
        if self.origin in {"edited", "manual"} and self.mutation_id is None:
            raise ValueError("mutation provenance is required")
        if self.origin == "edited" and (
            self.prior_canonical_revision_id is None or self.prior_block_id is None
        ):
            raise ValueError("edited canonical body requires prior ownership")
        if (self.prior_canonical_revision_id is None) != (self.prior_block_id is None):
            raise ValueError("canonical prior ownership must be complete")
        if (
            self.replacement_visual is not None
            and self.replacement_visual not in self.block.asset_refs
        ):
            raise ValueError("current visual requires a current asset binding")
        return self


class PageTransform(PrivateArtifactModel):
    physical_page: int = Field(ge=1)
    crop_box_points: tuple[float, float, float, float]
    rotation_degrees: Literal[0, 90, 180, 270]
    pixel_size: tuple[int, int]
    page_points_to_pixels: tuple[float, float, float, float, float, float]

    @model_validator(mode="after")
    def valid_transform(self) -> PageTransform:
        left, top, right, bottom = self.crop_box_points
        a, b, c, d, _, _ = self.page_points_to_pixels
        if (
            not all(isfinite(x) for x in (*self.crop_box_points, *self.page_points_to_pixels))
            or left >= right
            or top >= bottom
            or min(self.pixel_size) < 1
            or max(self.pixel_size) > 100_000
            or a * d == b * c
        ):
            raise ValueError("invalid page transform")
        return self


class PageAsset(PrivateArtifactModel):
    reference: GenerationArtifact
    location: SourceLocation
    transform: PageTransform | None = None
    masked_block_ids: tuple[UUID, ...] = Field(max_length=100_000)

    @model_validator(mode="after")
    def valid_page_asset(self) -> PageAsset:
        if len(set(self.masked_block_ids)) != len(self.masked_block_ids):
            raise ValueError("duplicate masked block")
        if self.transform is not None and (
            self.location.kind != "page"
            or self.location.physical_page != self.transform.physical_page
        ):
            raise ValueError("page asset transform location mismatch")
        return self


class RepresentationUnit(PrivateArtifactModel):
    representation_id: UUID
    entity_id: UUID
    entity_kind: Literal["page", "section", "block"]
    representation_kind: Literal["text", "page_visual", "region_visual", "navigation"]
    canonical_block_ids: tuple[UUID, ...] = Field(max_length=100_000)
    parent_entity_id: UUID | None = None
    location: SourceLocation
    content_reference: GenerationArtifact
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    searchable_text: str | None = Field(default=None, max_length=1_000_000, repr=False)
    exact_fields: dict[str, tuple[str, ...]] = Field(max_length=100, repr=False)

    @model_validator(mode="after")
    def valid_unit(self) -> RepresentationUnit:
        if self.parent_entity_id == self.entity_id:
            raise ValueError("representation parent cycle")
        if len(set(self.canonical_block_ids)) != len(self.canonical_block_ids):
            raise ValueError("duplicate represented block")
        if self.representation_kind == "text" and self.searchable_text is None:
            raise ValueError("text representation requires complete searchable text")
        if any(
            len(k) > 128 or len(v) > 1000 or any(len(x) > 1024 for x in v)
            for k, v in self.exact_fields.items()
        ):
            raise ValueError("exact fields exceed budget")
        return self


class RepresentationManifest(PrivateArtifactModel):
    canonical_revision_id: UUID
    source_revision_id: UUID
    profile: RepresentationProfile
    units: tuple[RepresentationUnit, ...] = Field(max_length=200_000)
    artifacts: tuple[GenerationArtifact, ...] = Field(max_length=200_000)
    chunk_content: GenerationArtifact | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    enrichment: GenerationArtifact | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    compilation: GenerationArtifact | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    coverage: Literal["complete", "partial"]
    coverage_gaps: tuple[str, ...] = Field(max_length=100_000)

    @model_validator(mode="after")
    def private_byte_budget(self) -> RepresentationManifest:
        if len(self._metadata_bytes()) > 8_000_000:
            raise ValueError("private artifact exceeds byte budget")
        return self

    def _metadata_bytes(self) -> bytes:
        return canonical_json_bytes(
            self.model_dump(mode="json", exclude={"units": {"__all__": {"searchable_text"}}})
        )

    def to_bytes(self) -> bytes:
        # Complete text remains in the measured content artifact. Runtime copies
        # retain it, while the durable receipt binds its scope, size and hash.
        value = type(self).model_validate(self.model_dump())
        return value._metadata_bytes()

    @model_validator(mode="after")
    def valid_manifest(self) -> RepresentationManifest:
        if len({u.representation_id for u in self.units}) != len(self.units):
            raise ValueError("duplicate representation")
        if (self.coverage == "complete") != (not self.coverage_gaps):
            raise ValueError("representation coverage must identify gaps")
        scopes = {(a.knowledge_base_id, a.document_id, a.version_id) for a in self.artifacts}
        if len(scopes) > 1 or any(
            a.version_id != self.canonical_revision_id for a in self.artifacts
        ):
            raise ValueError("representation artifact scope mismatch")
        if len({a.relative_path.casefold() for a in self.artifacts}) != len(self.artifacts):
            raise ValueError("duplicate representation artifact")
        by_path = {a.relative_path: a for a in self.artifacts}
        for reference in (self.chunk_content, self.enrichment, self.compilation):
            if reference and by_path.get(reference.relative_path) != reference:
                raise ValueError("unlisted derived artifact")
        if any(
            by_path.get(u.content_reference.relative_path) != u.content_reference
            for u in self.units
        ):
            raise ValueError("unlisted representation content")
        return self


class IndexCoverage(PrivateArtifactModel):
    generation_id: UUID
    canonical_revision_id: UUID
    expected_representation_ids: tuple[UUID, ...] = Field(max_length=200_000)
    indexed_representation_ids: tuple[UUID, ...] = Field(max_length=200_000)
    failures: dict[str, str] = Field(max_length=200_000)

    @model_validator(mode="after")
    def valid_coverage(self) -> IndexCoverage:
        expected = set(self.expected_representation_ids)
        indexed = set(self.indexed_representation_ids)
        failed = {UUID(key) for key in self.failures}
        if (
            len(expected) != len(self.expected_representation_ids)
            or len(indexed) != len(self.indexed_representation_ids)
            or not indexed <= expected
            or not failed <= expected
            or failed & indexed
        ):
            raise ValueError("invalid indexed representation coverage")
        if any(
            not v or len(v) > 80 or not v.replace("_", "").isalnum() for v in self.failures.values()
        ):
            raise ValueError("invalid safe failure category")
        return self
