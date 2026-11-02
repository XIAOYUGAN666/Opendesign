"""Durable, revision-checked commands and immutable management snapshots."""

from __future__ import annotations

import hashlib
import json
import mimetypes
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState
from src.modules.knowledge.exceptions import (
    KnowledgeChunkContentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock
from src.modules.knowledge.integrations.qdrant import KnowledgePoint
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeChunkIdentity,
    KnowledgeChunkVersion,
    KnowledgeDocument,
    KnowledgeMutation,
)
from src.modules.knowledge.schemas import (
    KnowledgeChunkContent,
    KnowledgeChunkMutationCommand,
    KnowledgeOperationItem,
    KnowledgeSourceLink,
)

CONTENT: TypeAdapter[KnowledgeChunkContent] = TypeAdapter(KnowledgeChunkContent)
PROFILE = "text-embedding-3-small:1536|Qdrant/bm25|google/gemini-embedding-2:768"


class RevisionChunk(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    chunk_id: UUID
    revision: int = Field(gt=0)
    ordinal: int = Field(ge=0)
    enabled: bool = True
    deleted: bool = False
    content: KnowledgeChunkContent
    source_links: tuple[KnowledgeSourceLink, ...] = ()
    origin: str = "parsed"

    @property
    def input_sha256(self) -> str:
        return command_hash(
            {"profile": PROFILE, "content": self.content.model_dump(mode="json", exclude_none=True)}
        )


def command_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def editable_fields(content: KnowledgeChunkContent) -> tuple[str, ...]:
    allowed = {"text", "html", "caption", "footnotes", "recognized_text", "latex", "language"}
    return tuple(
        key for key, value in content.model_dump().items() if key in allowed and value is not None
    )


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


def row_view(row: KnowledgeChunkVersion) -> RevisionChunk:
    return RevisionChunk.model_validate(
        {
            "chunk_id": row.chunk_id,
            "revision": row.revision,
            "ordinal": row.ordinal,
            "enabled": row.enabled,
            "deleted": row.deleted,
            "content": row.content_json,
            "source_links": row.source_links_json,
            "origin": row.origin,
        }
    )


async def load_revision(
    session: AsyncSession, document_id: UUID, version_id: UUID
) -> tuple[RevisionChunk, ...]:
    rows = (
        await session.scalars(
            select(KnowledgeChunkVersion)
            .where(
                KnowledgeChunkVersion.document_id == document_id,
                KnowledgeChunkVersion.version_id == version_id,
            )
            .order_by(KnowledgeChunkVersion.ordinal, KnowledgeChunkVersion.chunk_id)
        )
    ).all()
    return tuple(row_view(row) for row in rows)


async def save_revision(
    session: AsyncSession, document_id: UUID, version_id: UUID, rows: tuple[RevisionChunk, ...]
) -> None:
    for row in rows:
        if await session.get(KnowledgeChunkIdentity, row.chunk_id) is None:
            session.add(KnowledgeChunkIdentity(id=row.chunk_id, document_id=document_id))
            await session.flush()
        identity = await session.get(KnowledgeChunkIdentity, row.chunk_id)
        if identity is None or identity.document_id != document_id:
            raise KnowledgeRevisionConflict()
        session.add(
            KnowledgeChunkVersion(
                version_id=version_id,
                chunk_id=row.chunk_id,
                document_id=document_id,
                revision=row.revision,
                ordinal=row.ordinal,
                content_asset_id=uuid5(version_id, f"chunk-content:{row.chunk_id}"),
                point_kind=row.content.kind,
                enabled=row.enabled,
                deleted=row.deleted,
                content_json=row.content.model_dump(mode="json", exclude_none=True),
                source_links_json=[item.model_dump(mode="json") for item in row.source_links],
                asset_ids_json=[str(item) for item in getattr(row.content, "asset_ids", ())],
                origin=row.origin,
                input_sha256=row.input_sha256,
            )
        )


async def admit_chunk_mutation(
    session: AsyncSession,
    *,
    base_id: UUID,
    document_id: UUID,
    command: KnowledgeChunkMutationCommand,
    idempotency_key: UUID,
) -> KnowledgeMutation:
    # One short admission lock protects same-key retries across different documents.
    from sqlalchemy import func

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
    document = await session.scalar(
        select(KnowledgeDocument)
        .join(KnowledgeBase, KnowledgeBase.id == KnowledgeDocument.knowledge_base_id)
        .where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.knowledge_base_id == base_id,
            KnowledgeBase.state == KnowledgeBaseState.ACTIVE,
            KnowledgeDocument.state == DocumentState.ACTIVE,
        )
        .with_for_update(of=KnowledgeDocument)
    )
    if document is None or document.current_version_id is None:
        raise KnowledgeDocumentNotFound()
    rows = await load_revision(session, document_id, document.current_version_id)
    _, outcomes = apply_chunk_command(rows, command, allow_partial=len(command.targets) > 1)
    if all(item.state == "conflict" for item in outcomes):
        raise KnowledgeRevisionConflict()
    expected = {str(item.chunk_id): item.expected_revision for item in command.targets}
    if command.patch:
        expected[str(command.patch.chunk_id)] = command.patch.expected_revision
    operation = KnowledgeMutation(
        id=uuid4(),
        knowledge_base_id=base_id,
        document_id=document_id,
        idempotency_key=idempotency_key,
        command_sha256=digest,
        command_json=command.model_dump(mode="json"),
        expected_revisions_json=expected,
        state="queued",
    )
    session.add(operation)
    await session.flush()
    return operation


def asset_uuid(document_id: UUID, relative_path: str) -> UUID:
    return uuid5(document_id, "asset:" + relative_path)


def _safe_structure(value: object) -> JsonValue:
    if isinstance(value, dict):
        allowed = {
            "type",
            "content",
            "text",
            "level",
            "list_type",
            "attribute",
            "list_items",
            "item_type",
            "item_content",
            "ilevel",
            "prefix",
            "anchor",
        }
        return {str(key): _safe_structure(item) for key, item in value.items() if key in allowed}
    if isinstance(value, list):
        return [_safe_structure(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return None


def prepare_initial_snapshot(
    store: ArtifactStore,
    ids: ArtifactIds,
    points: tuple[KnowledgePoint, ...],
    blocks: tuple[NormalizedBlock, ...],
) -> ArtifactRecord:
    """Persist only verified representations; the file is never a public asset."""
    blocks_by_id = {block.block_id: block for block in blocks}
    rows = []
    representations = {}
    for ordinal, point in enumerate(points):
        payload = point.payload
        kind = payload.point_kind.value
        assets = tuple(asset_uuid(ids.document_id, path) for path in payload.asset_refs)
        content: dict[str, object] = {"kind": kind}
        if kind in {"text_chunk", "code", "auxiliary"}:
            content["text"] = payload.content or ""
            if kind == "text_chunk" and len(payload.block_ids) == 1:
                original = blocks_by_id[payload.block_id]
                if payload.content == original.text and isinstance(
                    original.raw_block.get("content"), dict
                ):
                    content["structure"] = [
                        {
                            "type": original.raw_block.get("type"),
                            "content": _safe_structure(original.raw_block["content"]),
                        }
                    ]
            if kind == "auxiliary":
                role = {
                    "header": "page_header",
                    "footer": "page_footer",
                    "aside": "page_aside_text",
                    "footnote": "page_footnote",
                    "caption": "page_footnote",
                    "reference": "page_footnote",
                }.get(payload.block_role, payload.block_role)
                content["role"] = role
            if kind == "code":
                raw = payload.raw_block.get("content")
                if isinstance(raw, dict) and raw.get("code_language"):
                    content["language"] = raw["code_language"]
        else:
            content["asset_ids"] = assets
            if kind == "table" and payload.content:
                content["html"] = payload.content
            if kind == "chart":
                source_block = blocks_by_id[payload.block_id]
                structured = source_block.raw_block.get("content")
                chart_html = structured.get("content") if isinstance(structured, dict) else None
                if isinstance(chart_html, str) and chart_html.strip():
                    content["html"] = chart_html
            if kind == "image":
                actual = blocks_by_id[payload.block_id].text
                if actual:
                    content["recognized_text"] = actual
            if kind == "formula" and payload.content:
                content["latex"] = payload.content
                structured = blocks_by_id[payload.block_id].raw_block.get("content")
                if isinstance(structured, dict) and structured.get("math_type"):
                    content["math_type"] = structured["math_type"]
        if payload.caption and kind in {"image", "chart", "table", "code"}:
            content["caption"] = "\n".join(payload.caption)
        if payload.footnote and kind not in {"code", "auxiliary", "text_chunk", "formula"}:
            content["footnotes"] = "\n".join(payload.footnote)
        if kind == "text_chunk":
            content.pop("caption", None)
        source_links = tuple(
            KnowledgeSourceLink.model_validate(
                {
                    "page_index": block.page_index,
                    "bbox": block.bbox if block.bbox_coordinate_space else None,
                    "coordinate_space": block.bbox_coordinate_space,
                }
            )
            for block_id in payload.block_ids
            if (block := blocks_by_id.get(block_id)) is not None
        )
        row = RevisionChunk(
            chunk_id=payload.chunk_id or payload.block_id,
            revision=1,
            ordinal=ordinal,
            content=CONTENT.validate_python(content),
            source_links=source_links,
        )
        rows.append(row.model_dump(mode="json"))
        representations[str(row.chunk_id)] = {
            "input_sha256": row.input_sha256,
            "points": [
                {
                    "content": payload.content,
                    "vectors": {
                        name: value.model_dump(mode="json")
                        if hasattr(value, "model_dump")
                        else value
                        for name, value in point.vectors.items()
                    },
                }
            ],
        }
    asset_records = {
        str(asset_uuid(ids.document_id, asset.relative_path)): {
            "relativePath": asset.relative_path,
            "sizeBytes": asset.size_bytes,
            "sha256": asset.sha256,
            "mediaType": mimetypes.guess_type(asset.relative_path)[0] or "application/octet-stream",
        }
        for block in blocks
        for asset in block.asset_refs
    }
    data = json.dumps(
        {
            "profile": PROFILE,
            "chunks": rows,
            "representations": representations,
            "assets": asset_records,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return store.write_immutable(ids, PurePosixPath("manifests/management.json"), BytesIO(data))


async def seed_initial_revision(
    session: AsyncSession, store: ArtifactStore, reference: ArtifactReference, expected_count: int
) -> None:
    with store.open_verified(reference) as source:
        snapshot = json.load(source)
    rows = tuple(RevisionChunk.model_validate(item) for item in snapshot["chunks"])
    if len(rows) != expected_count or len({row.chunk_id for row in rows}) != len(rows):
        raise ValueError("management snapshot does not cover published logical chunks")
    await save_revision(session, reference.ids.document_id, reference.ids.version_id, rows)
