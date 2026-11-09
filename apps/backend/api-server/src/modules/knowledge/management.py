"""Durable, revision-checked commands and immutable management snapshots."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import (
    CanonicalManifest,
    GenerationArtifact,
    SourceInventory,
)
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.classification import classify_content
from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState
from src.modules.knowledge.exceptions import (
    KnowledgeChunkContentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.models import (
    CanonicalRevision,
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeMutation,
    SourceRevision,
)
from src.modules.knowledge.representation.canonical import CanonicalReader
from src.modules.knowledge.representation.pages import PageRenderer
from src.modules.knowledge.representation.types import CanonicalBody
from src.modules.knowledge.retrieval.contracts import (
    PageLocation,
    PageRegion,
    SourceLocation,
    UnknownLocation,
)
from src.modules.knowledge.schemas import (
    KnowledgeChunkContent,
    KnowledgeChunkMutationCommand,
    KnowledgeOperationItem,
    KnowledgeSourceLink,
)

CONTENT: TypeAdapter[KnowledgeChunkContent] = TypeAdapter(KnowledgeChunkContent)


class RevisionChunk(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    chunk_id: UUID
    revision: int = Field(gt=0)
    ordinal: int = Field(ge=0)
    enabled: bool = True
    deleted: bool = False
    content: KnowledgeChunkContent
    location: SourceLocation = UnknownLocation(kind="unknown")
    source_links: tuple[KnowledgeSourceLink, ...] = ()
    origin: Literal["parsed", "edited", "manual"] = "parsed"


def command_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def editable_fields(content: KnowledgeChunkContent) -> tuple[str, ...]:
    allowed = {"text", "html", "caption", "footnotes", "recognized_text", "latex", "language"}
    return tuple(
        key for key, value in content.model_dump().items() if key in allowed and value is not None
    )


def source_link_locations(
    links: tuple[KnowledgeSourceLink, ...], *, inventory: SourceInventory
) -> tuple[SourceLocation, ...]:
    """Preserve user declarations separately from actual source/render geometry."""
    pages = {
        obj.location.physical_page
        for obj in inventory.objects
        if isinstance(obj.location, PageLocation)
    }
    locations: list[SourceLocation] = []
    try:
        for link in links:
            if link.page_index is None or link.page_index + 1 not in pages:
                raise ValueError("declared page is not in source inventory")
            region = None
            if link.bbox is not None:
                region = PageRegion.model_validate(
                    {
                        "bbox": link.bbox,
                        "coordinate_space": link.coordinate_space,
                    }
                )
            locations.append(
                PageLocation(kind="page", physical_page=link.page_index + 1, region=region)
            )
    except ValueError:
        raise KnowledgeChunkContentInvalid() from None
    return tuple(locations)


async def validate_source_links(
    session: AsyncSession,
    manifest: CanonicalManifest,
    links: tuple[KnowledgeSourceLink, ...],
    *,
    store: ArtifactStore,
) -> tuple[SourceLocation, ...]:
    locations = source_link_locations(links, inventory=manifest.inventory)
    source = await session.get(SourceRevision, manifest.source_revision_id)
    if source is None:
        raise KnowledgeChunkContentInvalid()
    record = manifest.source
    reference = ArtifactReference(
        ArtifactIds(record.knowledge_base_id, record.document_id, record.version_id),
        PurePosixPath(record.relative_path),
        record.size_bytes,
        record.sha256,
    )
    try:
        return PageRenderer(store).validate_locations(
            source, reference, ids=reference.ids, locations=locations
        )
    except ValueError:
        raise KnowledgeChunkContentInvalid() from None


def apply_chunk_command(
    rows: tuple[RevisionChunk, ...],
    command: KnowledgeChunkMutationCommand,
    *,
    allow_partial: bool = False,
) -> tuple[tuple[RevisionChunk, ...], tuple[KnowledgeOperationItem, ...]]:
    by_id = {row.chunk_id: row for row in rows}
    outcomes: list[KnowledgeOperationItem] = []
    if command.action == "create":
        assert command.create is not None
        item = command.create
        if item.chunk_id in by_id:
            raise KnowledgeRevisionConflict()
        by_id[item.chunk_id] = RevisionChunk(
            chunk_id=item.chunk_id,
            revision=1,
            ordinal=max((row.ordinal for row in rows), default=-1) + 1,
            enabled=item.enabled,
            content=item.content,
            source_links=item.source_links,
            origin="manual",
        )
        outcomes.append(KnowledgeOperationItem(target_id=item.chunk_id, state="applied"))
    else:
        targets = (
            ((command.patch.chunk_id, command.patch.expected_revision),)
            if command.patch
            else tuple((item.chunk_id, item.expected_revision) for item in command.targets)
        )
        for chunk_id, expected in targets:
            current = by_id.get(chunk_id)
            if current is None or current.deleted or current.revision != expected:
                if allow_partial and len(targets) > 1:
                    outcomes.append(
                        KnowledgeOperationItem(
                            target_id=chunk_id, state="conflict", reason="revision_conflict"
                        )
                    )
                    continue
                raise KnowledgeRevisionConflict()
            changes: dict[str, object] = {}
            if command.patch is not None:
                if not set(command.patch.fields) <= set(editable_fields(current.content)):
                    raise KnowledgeRevisionConflict()
                values = {**current.content.model_dump(), **command.patch.fields}
                if (
                    current.content.kind == "text_chunk"
                    and "text" in command.patch.fields
                    and command.patch.fields["text"] != current.content.text
                ):
                    values["structure"] = ()
                try:
                    content = CONTENT.validate_python(values)
                except ValidationError:
                    raise KnowledgeChunkContentInvalid() from None
                if content != current.content:
                    changes["content"] = content
            elif command.action == "delete":
                changes.update(deleted=True, enabled=False)
            elif current.enabled != (command.action == "enable"):
                changes["enabled"] = command.action == "enable"
            if changes:
                by_id[chunk_id] = current.model_copy(
                    update={**changes, "revision": current.revision + 1}
                )
            outcomes.append(
                KnowledgeOperationItem(
                    target_id=chunk_id, state="applied" if changes else "skipped"
                )
            )
    return tuple(sorted(by_id.values(), key=lambda row: (row.ordinal, row.chunk_id.hex))), tuple(
        outcomes
    )


def body_view(body: CanonicalBody, *, document_id: UUID, ordinal: int) -> RevisionChunk:
    """Public editing projection of the full verified artifact body."""
    block = body.block
    kind = classify_content(block.type, output_format="normalized", subtype=block.sub_type).value
    content: dict[str, object] = {"kind": kind}
    assets = tuple(asset_uuid(document_id, item.relative_path) for item in block.asset_refs)
    if kind in {"text_chunk", "code", "auxiliary"}:
        content["text"] = block.text or ""
        if kind == "text_chunk":
            content["structure"] = block.structure
        elif kind == "code":
            content["language"] = block.language
        else:
            content["role"] = {
                "header": "page_header",
                "footer": "page_footer",
                "aside": "page_aside_text",
                "footnote": "page_footnote",
                "reference": "page_footnote",
                "caption": "page_footnote",
            }.get(block.type, block.type)
    else:
        content["asset_ids"] = assets
        if kind in {"table", "chart"}:
            content["html"] = block.text
        elif kind == "formula":
            content.update(latex=block.text, math_type=block.math_type)
        elif kind == "image":
            content["recognized_text"] = block.text
    if kind in {"image", "chart", "table", "code"}:
        content["caption"] = "\n".join(block.captions) if block.captions else None
    if kind in {"image", "chart", "table"}:
        content["footnotes"] = "\n".join(block.footnotes) if block.footnotes else None
    links: tuple[KnowledgeSourceLink, ...] = (
        KnowledgeSourceLink.model_validate(
            {
                "page_index": block.page_index,
                "bbox": block.bbox if block.bbox_coordinate_space else None,
                "coordinate_space": block.bbox_coordinate_space,
            }
        ),
    )
    if body.declared_locations:
        declared = []
        for location in body.declared_locations:
            if not isinstance(location, PageLocation):
                raise KnowledgeChunkContentInvalid()
            declared.append(
                KnowledgeSourceLink(
                    page_index=location.physical_page - 1,
                    bbox=location.region.bbox if location.region else None,
                    coordinate_space=location.region.coordinate_space if location.region else None,
                )
            )
        links = tuple(declared)
    return RevisionChunk(
        chunk_id=block.block_id,
        revision=body.revision,
        ordinal=ordinal,
        enabled=body.enabled,
        deleted=body.deleted,
        content=CONTENT.validate_python(content),
        location=body.location,
        source_links=links,
        origin=body.origin,
    )


async def load_revision(
    session: AsyncSession, document_id: UUID, version_id: UUID, *, reader: CanonicalReader
) -> tuple[RevisionChunk, ...]:
    canonical = await session.get(CanonicalRevision, version_id)
    if canonical is None or canonical.document_id != document_id:
        raise KnowledgeDocumentNotFound()
    manifest = await reader.load_manifest(canonical)
    return tuple(
        body_view(reader.read_body(record), document_id=document_id, ordinal=ordinal)
        for ordinal, record in enumerate(manifest.blocks)
    )


class AdmissionChanged(KnowledgeRevisionConflict):
    """The verified observation changed before its short admission transaction."""


@dataclass(frozen=True)
class PreparedChunkAdmission:
    base_id: UUID
    document_id: UUID
    canonical_id: UUID
    canonical_sha256: str
    source_revision_id: UUID
    document_revision: int
    command_sha256: str


async def prepare_chunk_mutation(
    sessions: async_sessionmaker[AsyncSession],
    *,
    base_id: UUID,
    document_id: UUID,
    command: KnowledgeChunkMutationCommand,
    reader: CanonicalReader,
    store: ArtifactStore,
) -> PreparedChunkAdmission:
    """Verify immutable content and PDF declarations without admission owner locks."""
    from src.modules.knowledge.crud import current_canonical

    async with sessions() as session:
        document = await session.get(KnowledgeDocument, document_id)
        base = await session.get(KnowledgeBase, base_id)
        if (
            document is None
            or document.knowledge_base_id != base_id
            or base is None
            or base.state != KnowledgeBaseState.ACTIVE
            or document.state
            not in {DocumentState.ACTIVE, DocumentState.PROCESSING, DocumentState.FAILED}
        ):
            raise KnowledgeDocumentNotFound()
        canonical = await current_canonical(session, document_id)
        if canonical is None:
            raise KnowledgeDocumentNotFound()
    manifest = await reader.load_manifest(canonical)
    rows = tuple(
        body_view(reader.read_body(record), document_id=document_id, ordinal=i)
        for i, record in enumerate(manifest.blocks)
    )
    if command.create is not None:
        if command.create.source_links:
            async with sessions() as session:
                await validate_source_links(
                    session, manifest, command.create.source_links, store=store
                )
        needed = set(getattr(command.create.content, "asset_ids", ()))
        allowed = {asset for row in rows for asset in getattr(row.content, "asset_ids", ())}
        if needed - allowed:
            async with sessions() as session:
                intakes = (
                    await session.scalars(
                        select(KnowledgeMutation).where(
                            KnowledgeMutation.knowledge_base_id == base_id,
                            KnowledgeMutation.document_id == document_id,
                            KnowledgeMutation.command_json["scope"].as_string() == "image_intake",
                            KnowledgeMutation.state == "applied",
                        )
                    )
                ).all()
            for intake in intakes:
                value = (intake.result_json or {}).get("asset", {}).get("assetId")
                if isinstance(value, str):
                    try:
                        allowed.add(UUID(value))
                    except ValueError:
                        continue
        if needed - allowed:
            raise KnowledgeChunkContentInvalid()
    _, outcomes = apply_chunk_command(rows, command, allow_partial=len(command.targets) > 1)
    if all(item.state == "conflict" for item in outcomes):
        raise KnowledgeRevisionConflict()
    return PreparedChunkAdmission(
        base_id,
        document_id,
        canonical.id,
        canonical.manifest_sha256,
        canonical.source_revision_id,
        document.revision,
        command_hash(command.model_dump(mode="json")),
    )


async def admit_chunk_mutation(
    session: AsyncSession,
    *,
    base_id: UUID,
    document_id: UUID,
    command: KnowledgeChunkMutationCommand,
    idempotency_key: UUID,
    prepared: PreparedChunkAdmission,
) -> KnowledgeMutation:
    # One short admission lock protects same-key retries across different documents.
    from sqlalchemy import func

    await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
    await session.execute(
        select(func.pg_advisory_xact_lock(int.from_bytes(base_id.bytes[:8], "big", signed=True)))
    )
    digest = command_hash(command.model_dump(mode="json"))
    prior = await session.scalar(
        select(KnowledgeMutation).where(
            KnowledgeMutation.knowledge_base_id == base_id,
            KnowledgeMutation.idempotency_key == idempotency_key,
        )
    )
    if prior is not None:
        if prior.document_id != document_id or prior.command_sha256 != digest:
            raise KnowledgeRevisionConflict()
        return prior
    base = await session.get(KnowledgeBase, base_id, with_for_update=True)
    document = await session.scalar(
        select(KnowledgeDocument)
        .join(KnowledgeBase, KnowledgeBase.id == KnowledgeDocument.knowledge_base_id)
        .where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.knowledge_base_id == base_id,
            KnowledgeBase.state == KnowledgeBaseState.ACTIVE,
            KnowledgeDocument.state.in_(
                (DocumentState.ACTIVE, DocumentState.PROCESSING, DocumentState.FAILED)
            ),
        )
        .with_for_update(of=KnowledgeDocument)
    )
    from src.modules.knowledge.crud import current_canonical

    canonical = await current_canonical(session, document_id) if document is not None else None
    if canonical is None:
        raise KnowledgeDocumentNotFound()
    if base is None or base.state != KnowledgeBaseState.ACTIVE:
        raise KnowledgeDocumentNotFound()
    if (prepared.base_id, prepared.document_id, prepared.command_sha256) != (
        base_id,
        document_id,
        digest,
    ):
        raise KnowledgeRevisionConflict()
    if document is None or (
        canonical.id,
        canonical.manifest_sha256,
        canonical.source_revision_id,
        document.revision,
    ) != (
        prepared.canonical_id,
        prepared.canonical_sha256,
        prepared.source_revision_id,
        prepared.document_revision,
    ):
        raise AdmissionChanged()
    expected = {str(item.chunk_id): item.expected_revision for item in command.targets}
    if command.patch:
        expected[str(command.patch.chunk_id)] = command.patch.expected_revision
    operation = KnowledgeMutation(
        id=mutation_operation_id(base_id, idempotency_key),
        knowledge_base_id=base_id,
        document_id=document_id,
        idempotency_key=idempotency_key,
        command_sha256=digest,
        command_json={},
        expected_revisions_json=expected,
        expected_canonical_id=canonical.id,
        candidate_canonical_id=uuid4(),
        state="queued",
    )
    data = mutation_command_bytes(command)
    assert operation.candidate_canonical_id is not None
    reference = GenerationArtifact(
        knowledge_base_id=base_id,
        document_id=document_id,
        version_id=operation.candidate_canonical_id,
        relative_path="manifests/command.json",
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
    )
    operation.command_json = {
        "scope": "chunk_revision",
        "action": command.action,
        "ready": False,
        "command_reference": reference.model_dump(mode="json"),
    }
    session.add(operation)
    await session.flush()
    return operation


def asset_uuid(document_id: UUID, relative_path: str) -> UUID:
    return uuid5(document_id, "asset:" + relative_path)


def mutation_operation_id(base_id: UUID, key: UUID) -> UUID:
    return uuid5(base_id, "chunk-mutation:" + str(key))


def mutation_command_bytes(command: KnowledgeChunkMutationCommand) -> bytes:
    data = (
        json.dumps(
            command.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    if len(data) > 8_000_000:
        raise KnowledgeChunkContentInvalid()
    return data


def mutation_command_reference(operation: KnowledgeMutation) -> ArtifactReference:
    record = GenerationArtifact.model_validate(operation.command_json["command_reference"])
    if (
        record.knowledge_base_id != operation.knowledge_base_id
        or record.document_id != operation.document_id
        or record.relative_path != "manifests/command.json"
        or record.size_bytes > 8_000_000
    ):
        raise KnowledgeRevisionConflict()
    # The committed reference retains the original reserved root across candidate rebase.
    # Its full-file digest is independent of the command/idempotency digest.
    return ArtifactReference(
        ArtifactIds(record.knowledge_base_id, record.document_id, record.version_id),
        PurePosixPath(record.relative_path),
        record.size_bytes,
        record.sha256,
    )


def materialize_mutation_command(
    store: ArtifactStore, operation: KnowledgeMutation, command: KnowledgeChunkMutationCommand
) -> None:
    reference = mutation_command_reference(operation)
    data = mutation_command_bytes(command)
    if command_hash(command.model_dump(mode="json")) != operation.command_sha256 or (
        len(data),
        hashlib.sha256(data).hexdigest(),
    ) != (reference.size_bytes, reference.sha256):
        raise KnowledgeRevisionConflict()
    store.write_immutable(reference.ids, reference.relative_path, BytesIO(data))
    read_mutation_command(store, operation, allow_pending=True)


def read_mutation_command(
    store: ArtifactStore, operation: KnowledgeMutation, *, allow_pending: bool = False
) -> KnowledgeChunkMutationCommand:
    if operation.command_json.get("scope") != "chunk_revision" or (
        not allow_pending and operation.command_json.get("ready") is not True
    ):
        raise KnowledgeRevisionConflict()
    reference = mutation_command_reference(operation)
    with store.open_verified(reference) as stream:
        data = stream.read(8_000_001)
    if (
        len(data) > 8_000_000
        or len(data) != reference.size_bytes
        or hashlib.sha256(data).hexdigest() != reference.sha256
    ):
        raise KnowledgeRevisionConflict()
    command = KnowledgeChunkMutationCommand.model_validate_json(data)
    if (
        mutation_command_bytes(command) != data
        or command_hash(command.model_dump(mode="json")) != operation.command_sha256
    ):
        raise KnowledgeRevisionConflict()
    return command
