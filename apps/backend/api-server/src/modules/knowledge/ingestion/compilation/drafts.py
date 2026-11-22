from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date
from uuid import uuid5

from pydantic import Field

from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.ingestion.compilation.contracts import (
    Body,
    CompilationRecord,
    Contract,
    DatePrecision,
    RecordRole,
    Title,
)
from src.modules.knowledge.ingestion.compilation.evidence import DraftAnchor, SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk


class DraftRecord(Contract):
    key: Title
    title: Title
    text: Body = Field(default="", repr=False)
    category: str | None = Field(default=None, max_length=160)
    parent: Title | None = None
    source: Title | None = None
    target: Title | None = None
    date_text: str | None = Field(default=None, max_length=200)
    iso_date: str | None = Field(default=None, max_length=10)
    page: Title | None = None
    links: tuple[Title, ...] = Field(default=(), max_length=100)
    anchors: tuple[DraftAnchor, ...] = Field(default=(), max_length=64)


def stable_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def slug(text: str) -> str:
    return re.sub(r"[^\w]+", "-", stable_key(text)).strip("-_")[:200] or "untitled"


def _record_key(role: RecordRole, draft: DraftRecord) -> str:
    if role == "claim":
        value = stable_key(draft.text or draft.title)
        return hashlib.sha256(value.encode()).hexdigest()
    if role in {"relation", "sequence"}:
        parts = (draft.source or "", draft.target or "", draft.category or draft.title, draft.text)
        return hashlib.sha256("\0".join(stable_key(part) for part in parts).encode()).hexdigest()
    if role == "wiki_section":
        section = (slug(draft.page or draft.title), stable_key(draft.title), stable_key(draft.text))
        return hashlib.sha256("\0".join(section).encode()).hexdigest()
    return stable_key(draft.key)


def _date_fields(
    expression: str | None,
    iso: str | None,
) -> tuple[date | None, DatePrecision | None]:
    if not expression or not iso:
        return None, "unresolved" if expression else None
    explicit = tuple(
        int(value) for value in re.findall(r"[0-9]+", unicodedata.normalize("NFKC", expression))
    )
    date_parts = tuple(int(value) for value in re.findall(r"[0-9]+", iso))
    if not explicit or explicit != date_parts:
        return None, "unresolved"
    try:
        if re.fullmatch(r"[0-9]{4}", iso):
            return date(int(iso), 1, 1), "year"
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}", iso):
            return date.fromisoformat(iso + "-01"), "month"
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", iso):
            return date.fromisoformat(iso), "day"
    except ValueError:
        pass
    return None, "unresolved"


def materialize(
    kind: CompilationKind,
    scope: SourceScope,
    chunks: tuple[KnowledgeChunk, ...],
    drafts: tuple[tuple[RecordRole, DraftRecord], ...],
) -> tuple[CompilationRecord, ...]:
    by_chunk = {chunk.chunk_id: chunk for chunk in chunks}
    ids = {
        (role, _record_key(role, draft)): uuid5(
            scope.canonical_revision_id, f"{kind}/{role}/{_record_key(role, draft)}"
        )
        for role, draft in drafts
    }
    records: dict[tuple[RecordRole, str], CompilationRecord] = {}
    for role, draft in drafts:
        key = _record_key(role, draft)
        if not key:
            raise ValueError("invalid compiler record key")
        node_role: RecordRole = "entity" if role == "relation" else "event"
        sources = tuple(
            dict.fromkeys(
                scope.anchor(by_chunk[anchor.chunk_id], anchor)
                for anchor in draft.anchors
                if anchor.chunk_id in by_chunk
            )
        )
        exact = tuple(source.quote for source in sources if source.quote)
        date_text = draft.date_text
        if date_text and not any(
            date_text in by_chunk[source.chunk_id].content for source in sources
        ):
            date_text = None
        date_value, precision = _date_fields(date_text, draft.iso_date)
        if role != "claim" and not sources:
            continue
        parent_id = ids.get((role, stable_key(draft.parent))) if draft.parent else None
        if parent_id == ids[(role, key)]:
            parent_id = None
        from_id = ids.get((node_role, stable_key(draft.source))) if draft.source else None
        to_id = ids.get((node_role, stable_key(draft.target))) if draft.target else None
        if role in {"relation", "sequence"} and (from_id is None or to_id is None):
            continue
        record = CompilationRecord(
            id=ids[(role, key)],
            role=role,
            key=key,
            title=draft.title,
            text=draft.text,
            ordinal=min((by_chunk[source.chunk_id].ordinal for source in sources), default=0),
            parent_id=parent_id,
            from_id=from_id,
            to_id=to_id,
            category=draft.category,
            date_text=date_text,
            date_value=date_value,
            date_precision=precision,
            slug=slug(draft.page or draft.title) if role == "wiki_section" else None,
            wiki_title=(draft.page or draft.title) if role == "wiki_section" else None,
            related_slugs=tuple(dict.fromkeys(slug(item) for item in draft.links)),
            sources=sources,
            verified=bool(exact),
        )
        previous = records.get((role, key))
        if previous is not None:
            record = previous.model_copy(
                update={
                    "sources": tuple(dict.fromkeys((*previous.sources, *sources))),
                    "verified": previous.verified or record.verified,
                    "ordinal": min(previous.ordinal, record.ordinal),
                    "related_slugs": tuple(
                        dict.fromkeys((*previous.related_slugs, *record.related_slugs))
                    ),
                }
            )
        records[(role, key)] = record
    live = {record.id for record in records.values()}
    return tuple(
        record.model_copy(update={"parent_id": None}) if record.parent_id not in live else record
        for record in records.values()
        if (record.from_id is None or record.from_id in live)
        and (record.to_id is None or record.to_id in live)
    )
