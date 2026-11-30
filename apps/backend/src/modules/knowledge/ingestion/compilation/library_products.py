from __future__ import annotations

import hashlib
from datetime import date
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationRecord,
    CompilationSource,
    Contract,
    DatePrecision,
    DocumentProduct,
    Title,
)
from src.modules.knowledge.ingestion.compilation.drafts import stable_key

LibraryKind = Literal["navigation", "graph", "mindmap", "timeline", "wiki"]
LibraryRole = Literal[
    "topic", "document", "entity", "relation", "branch", "event", "sequence", "page"
]


class LibrarySection(Contract):
    title: Title
    text: str = Field(repr=False)
    sources: tuple[CompilationSource, ...]


class LibraryPart(Contract):
    kind: LibraryKind
    role: LibraryRole
    key: str
    title: Title
    sections: tuple[LibrarySection, ...]
    parent_id: UUID | None = None
    from_id: UUID | None = None
    to_id: UUID | None = None
    category: str | None = None
    slug: str | None = None
    related_slugs: tuple[str, ...] = ()
    date_text: str | None = None
    date_value: date | None = None
    date_precision: DatePrecision | None = None

    @property
    def sources(self) -> tuple[CompilationSource, ...]:
        return tuple(
            dict.fromkeys(source for section in self.sections for source in section.sources)
        )


class LibraryArtifactContent(LibraryPart):
    version_id: UUID
    record_id: UUID
    edited_markdown: str | None = Field(default=None, repr=False)

    @property
    def markdown(self) -> str:
        if self.edited_markdown is not None:
            return self.edited_markdown
        return "\n\n".join(
            f"## {section.title}\n\n{section.text}" if self.kind == "wiki" else section.text
            for section in self.sections
        )


def _key(kind: LibraryKind, role: LibraryRole, value: str) -> str:
    return hashlib.sha256(f"{kind}/{role}/{stable_key(value)}".encode()).hexdigest()


def library_record_id(base_id: UUID, key: str) -> UUID:
    return uuid5(base_id, f"compilation/{key}")


def contributions(
    base_id: UUID,
    document_id: UUID,
    title: str,
    document: tuple[DocumentProduct, ...],
) -> dict[str, LibraryPart]:
    rows: dict[str, LibraryPart] = {}

    def append(row: LibraryPart) -> None:
        previous = rows.get(row.key)
        rows[row.key] = merge_parts((previous, row)) if previous else row

    products = {item.template.kind: item for item in document}
    outline = products.get("page_index")
    tree = products.get("tree")
    summary = next((item for item in tree.records if item.key == "root"), None) if tree else None
    topical = (
        next((item for item in outline.records if item.parent_id is None), None)
        if outline
        else None
    )
    primary = summary or topical
    if primary:
        topic = topical.title if topical and topical.title != "正文" else primary.title
        topic_key = _key("navigation", "topic", topic)
        section = LibrarySection(title=title, text=primary.text, sources=primary.sources)
        append(
            LibraryPart(
                kind="navigation", role="topic", key=topic_key, title=topic, sections=(section,)
            )
        )
        append(
            LibraryPart(
                kind="navigation",
                role="document",
                key=_key("navigation", "document", str(document_id)),
                title=title,
                sections=(section,),
                parent_id=library_record_id(base_id, topic_key),
            )
        )

    def member_key(kind: Literal["graph", "mindmap", "timeline"], item: CompilationRecord) -> str:
        if kind == "graph":
            return _key(kind, "entity", f"{item.category or ''}/{item.title}")
        if kind == "timeline":
            return _key(
                kind,
                "event",
                f"{item.date_value or item.date_text}/{item.date_precision}/{item.title}",
            )
        return _key(kind, "branch", item.key)

    for kind in ("graph", "mindmap", "timeline"):
        product = products.get(kind)
        if product is None:
            continue
        ids = {item.id: member_key(kind, item) for item in product.records}
        for item in product.records:
            if not item.sources:
                continue
            role: LibraryRole = (
                "relation"
                if item.role == "relation"
                else "sequence"
                if item.role == "sequence"
                else "entity"
                if kind == "graph"
                else "event"
                if kind == "timeline"
                else "branch"
            )
            source = library_record_id(base_id, ids[item.from_id]) if item.from_id else None
            target = library_record_id(base_id, ids[item.to_id]) if item.to_id else None
            key = (
                _key(kind, role, f"{source}/{target}/{item.category or item.title}")
                if source
                else ids[item.id]
            )
            append(
                LibraryPart(
                    kind=kind,
                    role=role,
                    key=key,
                    title=item.title,
                    sections=(
                        LibrarySection(
                            title=title, text=item.text or item.title, sources=item.sources
                        ),
                    ),
                    parent_id=library_record_id(base_id, ids[item.parent_id])
                    if item.parent_id
                    else None,
                    from_id=source,
                    to_id=target,
                    category=item.category,
                    date_text=item.date_text,
                    date_precision=item.date_precision,
                    date_value=item.date_value,
                )
            )
    wiki = products.get("wiki")
    if wiki:
        for item in wiki.records:
            if not item.slug or not item.sources:
                continue
            page_type = "entity" if item.category == "entity" else "topic"
            append(
                LibraryPart(
                    kind="wiki",
                    role="page",
                    key=_key("wiki", "page", f"{page_type}/{item.slug}"),
                    title=item.wiki_title or item.title,
                    slug=item.slug,
                    category=page_type,
                    related_slugs=item.related_slugs,
                    sections=(
                        LibrarySection(title=item.title, text=item.text, sources=item.sources),
                    ),
                )
            )
    return rows


def merge_parts(parts: tuple[LibraryPart, ...]) -> LibraryPart:
    first = parts[0]
    sections: dict[tuple[str, str], LibrarySection] = {}
    for part in parts:
        if (part.key, part.kind, part.role) != (first.key, first.kind, first.role):
            raise ValueError("library contribution key mismatch")
        for section in part.sections:
            key = (stable_key(section.title), section.text)
            existing = sections.get(key)
            if existing is not None:
                section = existing.model_copy(
                    update={"sources": tuple(dict.fromkeys((*existing.sources, *section.sources)))}
                )
            sections[key] = section
    return first.model_copy(
        update={
            "sections": tuple(sections.values()),
            "related_slugs": tuple(sorted({link for part in parts for link in part.related_slugs})),
        }
    )
