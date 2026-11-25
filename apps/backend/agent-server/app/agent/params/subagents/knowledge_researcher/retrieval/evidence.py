from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable

from pydantic import Field

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    ChunkReadRequest,
    ChunkReadTarget,
    CompilationSource,
    End,
    EvidenceReadTarget,
    OriginalChunkView,
    PageLocation,
    PublicationSnapshotView,
    ReadRequest,
    ResearchValidateRequest,
    SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    RetrievalModel,
)

Snapshot = Callable[[], Awaitable[PublicationSnapshotView]]
_STALE = frozenset(
    {
        "research_context_expired",
        "research_context_stale",
        "research_context_unavailable",
    }
)


class EvidenceRead(RetrievalModel):
    targets: tuple[ChunkReadTarget, ...] = Field(min_length=1, max_length=8)
    raw: bool = False
    neighbors: bool = False


class EvidenceRecord(RetrievalModel):
    evidence_id: str
    statement: OriginalChunkView


class EvidenceSession:
    def __init__(
        self,
        authority: KnowledgeSearchClient,
        snapshot: Snapshot,
        correlation: SafeSearchCorrelation,
        *,
        refresh: Snapshot | None = None,
    ) -> None:
        self.authority = authority
        self.snapshot = snapshot
        self.correlation = correlation
        self.refresh = refresh
        self.records: dict[str, EvidenceRecord] = {}
        self.unbounded_text_reads: set[str] = set()

    @staticmethod
    def table_spans(chunk: OriginalChunkView) -> list[dict]:
        spans = []
        for span in chunk.table_spans:
            location = span.locator.location
            if not isinstance(location, PageLocation):
                continue
            heading = chunk.text[:span.start].rstrip().rsplit("\n", 1)[-1]
            spans.append({
                "start": span.start, "end": span.end,
                "location": location.model_dump(mode="json", by_alias=True, exclude={"region"}),
                **({"preceding_line": heading} if 0 < len(heading) <= 200 and "<" not in heading else {}),
            })
        return spans

    def register(self, item: OriginalChunkView) -> EvidenceRecord | None:
        if not (item.original and item.locators and (item.text or item.visuals)):
            return None
        address = f"{item.source_revision_id}:{item.canonical_revision_id}:{item.chunk_id}:{item.start}:{item.end}"
        digest = hashlib.sha256(address.encode()).hexdigest()
        record = EvidenceRecord(evidence_id=digest, statement=item)
        previous = self.records.setdefault(digest, record)
        if item.visuals and not previous.statement.visuals:
            self.records[digest] = record
        return self.records[digest]

    async def validate(
        self, evidence_ids: tuple[str, ...]
    ) -> tuple[EvidenceRecord, ...]:
        snapshot = await self.snapshot()
        by_revision = {
            member.canonical_revision_id: member.source_revision_id
            for member in snapshot.members
        }
        candidates = []
        for identifier in dict.fromkeys(evidence_ids):
            record = self.records.get(identifier)
            if record is None:
                continue
            item = record.statement
            if by_revision.get(item.canonical_revision_id) != item.source_revision_id:
                self.records.pop(identifier, None)
                continue
            candidates.append(record)
        if not candidates:
            return ()
        all_locators = {
            locator.model_dump_json(): locator
            for record in candidates
            for locator in record.statement.locators
        }

        async def verified(locators):
            result = await self.authority.validate(
                snapshot.id, ResearchValidateRequest(correlation=self.correlation, evidence=list(locators))
            )
            return result.status == "valid"

        if len(all_locators) <= 256 and await verified(all_locators.values()):
            return tuple(candidates)
        return tuple([
            record for record in candidates
            if len(record.statement.locators) <= 256 and await verified(record.statement.locators)
        ])

    @staticmethod
    def quote_target(source: CompilationSource) -> ChunkReadTarget:
        return ChunkReadTarget(
            canonical_revision_id=source.canonical_revision_id,
            source_revision_id=source.source_revision_id,
            chunk_id=source.chunk_id,
            start=source.start.root if source.start is not None else 0,
            end=source.end.root if source.end is not None else None,
            quote=source.quote,
        )

    async def read(
        self, request: EvidenceRead, *, visuals: bool = False, fallback: bool = True
    ) -> dict:
        targets = []
        invalid = {}
        for index, target in enumerate(request.targets):
            if request.raw:
                target = target.model_copy(update={"quote": None})
            if target.end is None and target.quote and target.quote.root:
                target = target.model_copy(update={"end": End(root=target.start + len(target.quote.root))})
            if (target.end is not None and target.end.root <= target.start
                    or target.quote is not None and target.end is None):
                invalid[index] = {"status": "invalid_range", "target": target.model_dump(mode="json", by_alias=True)}
            else:
                targets.append(target)
        result = await self._read(tuple(targets), request, visuals=visuals, fallback=fallback) if targets else {"status": "ok", "items": []}
        if invalid and result["status"] == "ok":
            items = iter(result["items"])
            result["items"] = [invalid[index] if index in invalid else next(items) for index in range(len(request.targets))]
        return result

    async def _read(self, targets, request: EvidenceRead, *, visuals: bool, fallback: bool) -> dict:
        snapshot = await self.snapshot()
        request_body = ChunkReadRequest(
            correlation=self.correlation,
            targets=list(targets),
            neighbors=request.neighbors,
            visuals=visuals,
        )
        replaced = ()
        active_targets = targets
        try:
            result = await self.authority.read_chunks(snapshot.id, request_body)
        except KnowledgeSearchClientError as error:
            if error.code not in _STALE:
                raise
            if self.refresh is None:
                return self._requery(targets)
            snapshot = await self.refresh()
            live = {
                (member.canonical_revision_id, member.source_revision_id)
                for member in snapshot.members
            }

            def current(target):
                return (target.canonical_revision_id, target.source_revision_id) in live

            replaced = tuple(target for target in targets if not current(target))
            for identifier, record in tuple(self.records.items()):
                if not current(record.statement):
                    self.records.pop(identifier, None)
            surviving = [target for target in targets if current(target)]
            if not surviving:
                return self._requery(replaced)
            active_targets = tuple(surviving)
            result = await self.authority.read_chunks(
                snapshot.id, request_body.model_copy(update={"targets": surviving})
            )
        if fallback and not request.raw:
            missing = {
                index: target.model_copy(
                    update={"quote": None, "start": 0, "end": None}
                )
                for index, (target, item) in enumerate(
                    zip(active_targets, result.items, strict=True)
                )
                if item.primary is None and target.quote is not None
            }
            if missing:
                reread = await self.authority.read_chunks(
                    snapshot.id,
                    request_body.model_copy(
                        update={
                            "targets": list(missing.values()),
                            "neighbors": True,
                        }
                    ),
                )
                restored = dict(zip(missing, reread.items, strict=True))
                result = result.model_copy(
                    update={
                        "items": [
                            restored.get(index, item)
                            for index, item in enumerate(result.items)
                        ]
                    }
                )
        output = []
        for target, item in zip(active_targets, result.items, strict=True):
            if item.primary is None:
                output.append(
                    {
                        "status": "unavailable",
                        "target": item.address.model_dump(mode="json"),
                    }
                )
                continue

            def view(chunk):
                record = self.register(chunk)
                spans = self.table_spans(chunk) if record else []
                return chunk.model_dump(mode="json", by_alias=True, exclude={"table_spans"}) | {
                    "evidence_id": record.evidence_id if record else None,
                    **({"sourceTables": spans} if spans else {}),
                }

            result_item = {
                "primary": view(item.primary),
                "neighbors": [view(chunk) for chunk in item.neighbors],
            }
            if request.raw and target.end is None and result_item["primary"]["evidence_id"]:
                self.unbounded_text_reads.add(result_item["primary"]["evidence_id"])
            if visuals and item.primary.visual_targets:
                raw = await self.authority.read(
                    snapshot.id,
                    ReadRequest(
                        correlation=self.correlation,
                        targets=[
                            EvidenceReadTarget(kind="evidence", locator=locator)
                            for locator in item.primary.visual_targets[:12]
                        ],
                        include_visual=True,
                    ),
                )
                result_item["original_media"] = raw.model_dump(
                    mode="json", by_alias=True
                )
            output.append(result_item)
        if replaced:
            return self._requery(replaced) | {"items": output}
        return {"status": "ok", "items": output}

    @staticmethod
    def _requery(targets) -> dict:
        return {
            "status": "requery_required",
            "targets": [
                target.model_dump(mode="json", by_alias=True) for target in targets
            ],
        }
