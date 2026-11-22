from __future__ import annotations

import hashlib
from uuid import UUID

import re2

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    PublicationSnapshotView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    CHUNK_FIELDS,
    QDRANT_ERRORS,
    DirectRetrieval,
    hit,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import libraries
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    GrepInput,
    GrepMatch,
    GrepResult,
    RetrievalFailure,
    ScanContinuation,
)

_RAW_FIELDS = (*CHUNK_FIELDS, "search_text", "body_length")
_MAX_MATCHES = 60


async def grep_chunks(
    engine: DirectRetrieval, snapshot: PublicationSnapshotView, request: GrepInput
) -> GrepResult:
    engine.require_current(snapshot)
    opts = re2.Options()
    opts.case_sensitive = request.case_sensitive
    opts.log_errors = False
    try:
        pattern = re2.compile(request.pattern, options=opts)
    except re2.error:
        raise KnowledgeSearchClientError("invalid_regex") from None
    request_key = hashlib.sha256(
        request.model_dump_json(exclude={"continuation"}).encode()
    ).hexdigest()
    selected = libraries(snapshot, request.target)
    offsets = dict.fromkeys(library.id for library in selected)
    if request.continuation is not None:
        if request.candidate_query is not None or (
            request.continuation.snapshot_id != snapshot.id
            or request.continuation.request_key != request_key
            or not request.continuation.offsets.keys() <= offsets.keys()
        ):
            raise KnowledgeSearchClientError("knowledge_scope_invalid")
        offsets = dict(request.continuation.offsets)
    matches, failures, covered = [], [], []
    checked = 0

    def inspect(points, library):
        nonlocal checked
        for point in points:
            source = hit(point, library, 1, request.target)
            if source is None:
                continue
            raw = point.payload.get("search_text", "")
            body = raw[: point.payload.get("body_length", len(raw))]
            checked += 1
            if (found := pattern.search(body)) is not None:
                matches.append(
                    GrepMatch(
                        hit=source.model_copy(
                            update={
                                "excerpt": body[
                                    max(0, found.start() - 80) : found.start() + 400
                                ]
                            }
                        ),
                        start=found.start(),
                        end=found.end(),
                        match=found.group()[:500],
                    )
                )

    for library in selected:
        if library.id not in offsets:
            continue
        if checked >= request.scan_limit or len(matches) >= _MAX_MATCHES:
            break
        try:
            if request.candidate_query:
                points = await engine.ranked(
                    library,
                    request.target,
                    request.candidate_query,
                    "lexical",
                    fields=_RAW_FIELDS,
                    limit=min(
                        48, request.scan_limit - checked, _MAX_MATCHES - len(matches)
                    ),
                )
                inspect(points, library)
                covered.append(library.id)
                continue
            while checked < request.scan_limit and len(matches) < _MAX_MATCHES:
                async with engine.slots:
                    rows, cursor = await engine.client.scroll(
                        library.index.collection,
                        scroll_filter=library.scope(request.target),
                        limit=min(
                            50,
                            request.scan_limit - checked,
                            _MAX_MATCHES - len(matches),
                        ),
                        offset=str(offsets[library.id])
                        if offsets[library.id]
                        else None,
                        with_payload=list(_RAW_FIELDS),
                        with_vectors=False,
                    )
                inspect(rows, library)
                if cursor is None:
                    del offsets[library.id]
                    covered.append(library.id)
                    break
                offsets[library.id] = UUID(str(cursor))
        except QDRANT_ERRORS:
            failures.append(
                RetrievalFailure(
                    knowledge_base_id=library.id, code="qdrant_unavailable"
                )
            )
    continuation = (
        ScanContinuation(
            offsets=offsets, snapshot_id=snapshot.id, request_key=request_key
        )
        if offsets and not request.candidate_query
        else None
    )
    return GrepResult(
        matches=tuple(matches),
        checked_chunks=checked,
        covered_library_ids=tuple(covered),
        complete=not request.candidate_query and continuation is None and not failures,
        mode="bm25_candidates" if request.candidate_query else "all",
        continuation=continuation,
        failures=tuple(failures),
    )
