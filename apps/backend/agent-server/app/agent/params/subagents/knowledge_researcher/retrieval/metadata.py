from __future__ import annotations

import asyncio
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator
from qdrant_client import models as q

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    PublicationSnapshotView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    QDRANT_ERRORS,
    DirectRetrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import (
    libraries,
    match,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    RetrievalFailure,
    RetrievalModel,
    SearchTarget,
)

Scalar = str | int | float | bool


class MetadataCondition(RetrievalModel):
    field: Annotated[str, Field(pattern=r"^[\w-]{1,64}$")]
    kind: Literal["text", "text_list", "integer", "number", "boolean", "date"]
    operator: Literal["eq", "in", "not_eq", "gte", "lte", "contains", "is_null"]
    value: Scalar | tuple[Scalar, ...] | None = None
    case_sensitive: bool = True

    @model_validator(mode="after")
    def valid_operand(self) -> MetadataCondition:
        if self.operator == "is_null":
            if self.value is not None:
                raise ValueError("is_null takes no value")
            return self
        if self.operator == "in":
            if not isinstance(self.value, tuple) or not 1 <= len(self.value) <= 100:
                raise ValueError("in requires a list of values")
            values = self.value
        else:
            values = (self.value,)
        for value in values:
            expected = {
                "text": (str,),
                "text_list": (str,),
                "date": (str,),
                "integer": (int,),
                "number": (int, float),
                "boolean": (bool,),
            }[self.kind]
            if type(value) not in expected:
                raise ValueError("metadata value does not match its type")
            if self.kind == "date":
                date.fromisoformat(value)
        if self.operator in ("gte", "lte") and self.kind not in (
            "date",
            "integer",
            "number",
        ):
            raise ValueError("range requires numeric or date values")
        if self.operator == "contains" and self.kind not in ("text", "text_list"):
            raise ValueError("contains requires strings")
        return self

    @property
    def path(self) -> str:
        return f"metadata.{self.kind}.{self.field}"

    def native(self):
        if not self.case_sensitive or self.operator in (
            "not_eq",
            "contains",
            "is_null",
        ):
            return None
        values = self.value if isinstance(self.value, tuple) else (self.value,)
        if self.operator in ("gte", "lte"):
            bound = values[0]
            if self.kind == "date":
                return q.FieldCondition(
                    key=self.path,
                    range=q.DatetimeRange(**{self.operator: f"{bound}T00:00:00Z"}),
                )
            return q.FieldCondition(
                key=self.path, range=q.Range(**{self.operator: bound})
            )
        if self.kind == "date":
            predicates = [
                q.FieldCondition(
                    key=self.path,
                    range=q.DatetimeRange(
                        gte=f"{value}T00:00:00Z",
                        lte=f"{value}T00:00:00Z",
                    ),
                )
                for value in values
            ]
        elif self.kind == "number":
            predicates = [
                q.FieldCondition(key=self.path, range=q.Range(gte=value, lte=value))
                for value in values
            ]
        else:
            predicates = [match(self.path, value) for value in values]
        return predicates[0] if len(predicates) == 1 else q.Filter(should=predicates)

    def matches(self, value: object) -> bool:
        if self.operator == "is_null":
            return value is None
        if value is None:
            return False
        actual = value if isinstance(value, list) else [value]
        expected = self.value if isinstance(self.value, tuple) else (self.value,)

        def normalized(item):
            return (
                item.casefold()
                if isinstance(item, str) and not self.case_sensitive
                else item
            )

        comparisons = [(normalized(a), normalized(b)) for a in actual for b in expected]
        if self.operator == "not_eq":
            return all(a != b for a, b in comparisons)
        if self.operator == "contains":
            return any(str(b) in str(a) for a, b in comparisons)
        try:
            if self.operator == "gte":
                return any(a >= b for a, b in comparisons)
            if self.operator == "lte":
                return any(a <= b for a, b in comparisons)
        except TypeError:
            return False
        return any(
            type(a) is type(b) and a == b or self.kind == "number" and a == b
            for a, b in comparisons
        )


class MetadataSearch(RetrievalModel):
    target: SearchTarget = Field(default_factory=SearchTarget)
    groups: tuple[
        Annotated[tuple[MetadataCondition, ...], Field(min_length=1, max_length=20)],
        ...,
    ] = Field(min_length=1, max_length=10)
    limit: int = Field(default=60, ge=1, le=100)


class MetadataHit(RetrievalModel):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    metadata_revision: int
    values: dict[str, Scalar | list[str]]


class MetadataResult(RetrievalModel):
    hits: tuple[MetadataHit, ...]
    complete: bool
    failures: tuple[RetrievalFailure, ...] = ()


async def search_metadata(
    engine: DirectRetrieval,
    snapshot: PublicationSnapshotView,
    request: MetadataSearch,
    *,
    all_matches: bool = False,
) -> MetadataResult:
    engine.require_current(snapshot)
    limit = len(snapshot.members) if all_matches else request.limit
    native_groups = [
        [condition.native() for condition in group] for group in request.groups
    ]
    extra = (
        (
            q.Filter(
                should=[
                    q.Filter(
                        must=[condition for condition in group if condition is not None]
                    )
                    for group in native_groups
                ]
            ),
        )
        if all(
            any(condition is not None for condition in group) for group in native_groups
        )
        else ()
    )

    async def scan(library):
        output = []
        cursor = None
        try:
            while True:
                async with engine.slots:
                    rows, cursor = await engine.client.scroll(
                        library.index.collection,
                        scroll_filter=library.scope(
                            request.target, "metadata", extra=extra
                        ),
                        offset=cursor,
                        with_payload=True,
                        with_vectors=False,
                        limit=100,
                    )
                for row in rows:
                    p = row.payload or {}
                    member = library.members.get(
                        UUID(str(p.get("canonical_revision_id")))
                    )
                    if (
                        member is None
                        or member.metadata_revision != p.get("metadata_revision")
                        or (
                            request.target.document_ids
                            and member.document_id not in request.target.document_ids
                        )
                        or any(
                            str(getattr(member, key)) != str(p.get(key))
                            for key in (
                                "knowledge_base_id",
                                "document_id",
                                "source_revision_id",
                            )
                        )
                    ):
                        continue
                    values = p.get("metadata_values", {})
                    typed = p.get("metadata", {})

                    def observed(condition):
                        value = typed.get(condition.kind, {}).get(condition.field)
                        return (
                            value.split("T", 1)[0]
                            if condition.kind == "date" and isinstance(value, str)
                            else value
                        )

                    if not any(
                        all(
                            condition.matches(observed(condition))
                            for condition in group
                        )
                        for group in request.groups
                    ):
                        continue
                    output.append(
                        MetadataHit(
                            knowledge_base_id=library.id,
                            document_id=member.document_id,
                            source_revision_id=member.source_revision_id,
                            canonical_revision_id=member.canonical_revision_id,
                            metadata_revision=member.metadata_revision,
                            values=values,
                        )
                    )
                    if len(output) > limit:
                        return output, False, None
                if cursor is None:
                    return output, True, None
        except (*QDRANT_ERRORS, ValueError, TypeError):
            return (
                output,
                False,
                RetrievalFailure(
                    knowledge_base_id=library.id, code="qdrant_unavailable"
                ),
            )

    results = await asyncio.gather(
        *(scan(library) for library in libraries(snapshot, request.target))
    )
    hits = tuple(item for rows, _, _ in results for item in rows)
    return MetadataResult(
        hits=hits[:limit],
        complete=len(hits) <= limit and all(done for _, done, _ in results),
        failures=tuple(issue for _, _, issue in results if issue is not None),
    )
