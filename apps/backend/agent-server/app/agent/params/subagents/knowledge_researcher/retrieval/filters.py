from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from uuid import UUID

from qdrant_client import models as q

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    PublicationSnapshotView,
    PublishedLibraryIndexView,
    PublishedRevisionView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    ExactLocation,
    SearchTarget,
)


def match(field: str, value: str | int | bool) -> q.FieldCondition:
    return q.FieldCondition(key=field, match=q.MatchValue(value=value))


def any_id(field: str, ids) -> q.FieldCondition:
    return q.FieldCondition(
        key=field, match=q.MatchAny(any=[str(value) for value in sorted(ids)])
    )


@dataclass(frozen=True)
class LibraryScope:
    index: PublishedLibraryIndexView
    members: dict[UUID, PublishedRevisionView]

    @property
    def id(self) -> UUID:
        return self.index.knowledge_base_id

    def scope(self, target: SearchTarget, kind: str = "chunk", *, extra=()) -> q.Filter:
        conditions = [
            match("knowledge_base_id", str(self.id)),
            match("scope", "document"),
            match("kind", kind),
            match("encoding_id", self.index.encoding_id),
        ]
        members = tuple(
            member
            for member in self.members.values()
            if not target.document_ids or member.document_id in target.document_ids
        )
        if kind == "metadata":
            by_revision: dict[int, list[UUID]] = {}
            for member in members:
                if member.metadata_revision is not None:
                    by_revision.setdefault(member.metadata_revision, []).append(
                        member.canonical_revision_id
                    )
            if by_revision:
                conditions.append(
                    q.Filter(
                        should=[
                            q.Filter(
                                must=[
                                    match("metadata_revision", revision),
                                    any_id("canonical_revision_id", ids),
                                ]
                            )
                            for revision, ids in by_revision.items()
                        ]
                    )
                )
            else:
                conditions.append(q.HasIdCondition(has_id=[]))
        else:
            conditions.append(
                any_id(
                    "canonical_revision_id",
                    {member.canonical_revision_id for member in members},
                )
            )
        return q.Filter(must=[*conditions, *extra])

    def idf(self) -> q.SearchParams:
        return q.SearchParams(idf=q.IdfCorpusParams(corpus=self.scope(SearchTarget())))


def libraries(
    snapshot: PublicationSnapshotView, target: SearchTarget
) -> tuple[LibraryScope, ...]:
    grouped: dict[UUID, dict[UUID, PublishedRevisionView]] = {}
    for member in snapshot.members:
        if member.metadata_revision is not None:
            grouped.setdefault(member.knowledge_base_id, {})[
                member.canonical_revision_id
            ] = member
    return tuple(
        LibraryScope(index, grouped[index.knowledge_base_id])
        for index in snapshot.libraries
        if index.knowledge_base_id in grouped
        and (
            not target.knowledge_base_ids
            or index.knowledge_base_id in target.knowledge_base_ids
        )
        and (
            not target.document_ids
            or any(
                member.document_id in target.document_ids
                for member in grouped[index.knowledge_base_id].values()
            )
        )
    )


def exact(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).translate(
        str.maketrans("‐‑–—", "----")
    )
    return "".join(value.upper().split())


def block_types(kinds):
    selected = set(kinds)
    for aliases in ({"image", "picture", "figure"}, {"equation", "formula"}):
        if selected & aliases:
            selected.update(aliases)
    return q.FieldCondition(key="block_type", match=q.MatchAny(any=sorted(selected)))


def location_conditions(location: ExactLocation) -> list:
    fields = {
        "document_name": location.document_name,
        "chunk_id": location.chunk_id,
        "canonical_revision_id": location.canonical_revision_id,
        "standard_number": exact(location.standard_number)
        if location.standard_number
        else None,
        "clause_number": exact(location.clause_number).removeprefix("§")
        if location.clause_number
        else None,
        "printed_label": location.printed_label,
        "section_path": location.section_title,
        "slide_number": location.slide_number,
    }
    conditions = [
        match(key, str(value) if isinstance(value, UUID) else value)
        for key, value in fields.items()
        if value is not None
    ]
    if location.block_type:
        conditions.append(block_types((location.block_type,)))
    if location.point_ids:
        conditions.append(
            q.HasIdCondition(has_id=[str(item) for item in location.point_ids])
        )
    if location.physical_pages:
        conditions.append(
            q.FieldCondition(
                key="physical_page",
                range=q.Range(
                    gte=location.physical_pages.first,
                    lte=location.physical_pages.last,
                ),
            )
        )
    if location.rows or location.columns:
        nested = (
            [match("sheet_name", location.sheet_name)] if location.sheet_name else []
        )
        for prefix, span in (("row", location.rows), ("column", location.columns)):
            if span:
                nested += [
                    q.FieldCondition(
                        key=f"{prefix}_first", range=q.Range(lte=span.last)
                    ),
                    q.FieldCondition(
                        key=f"{prefix}_last", range=q.Range(gte=span.first)
                    ),
                ]
        conditions.append(
            q.NestedCondition(
                nested=q.Nested(key="cell_spans", filter=q.Filter(must=nested))
            )
        )
    elif location.sheet_name:
        conditions.append(match("sheet_name", location.sheet_name))
    return conditions
