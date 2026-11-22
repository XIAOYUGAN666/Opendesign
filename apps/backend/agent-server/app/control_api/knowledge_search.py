"""Internal knowledge search and diagnostics for the Desktop."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from secrets import compare_digest
from time import perf_counter
from typing import Annotated
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import Field, TypeAdapter, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.agent.params.model.environment import (
    MissingModelEnvironmentError,
    load_model_environment,
)
from app.agent.params.model.factory import create_model
from app.agent.params.model.types import ModelId
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    AllActiveGlobalScope,
    ResearchOpenRequest,
    SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    open_direct_retrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.metadata import (
    MetadataSearch,
    search_metadata,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    Query,
    RecallMode,
    RetrievalModel,
    RetrievalResult,
    SearchInput,
    SearchTarget,
)
from app.control_api.auth import bearer_token, has_expected_control_host

_MAX_REQUEST_BYTES = 128 * 1024
Language = Annotated[str, Field(pattern=r"^[\w -]{1,32}$")]
Translation = Callable[[str, tuple[str, ...]], Awaitable[str]]


class KnowledgeSearchRequest(RetrievalModel):
    query: Query
    mode: RecallMode = "hybrid"
    target: SearchTarget = Field(default_factory=SearchTarget)
    group_by_document: bool = False
    limit: int = Field(default=12, ge=1, le=100)
    minimum_score: float | None = Field(default=None, allow_inf_nan=False)
    cross_languages: tuple[Language, ...] = Field(default=(), max_length=8)
    metadata: MetadataSearch | None = None


class SearchTimings(RetrievalModel):
    snapshot: float = Field(ge=0)
    translation: float = Field(ge=0)
    metadata: float = Field(ge=0)
    retrieval: float = Field(ge=0)
    total: float = Field(ge=0)


class KnowledgeSearchResponse(RetrievalModel):
    result: RetrievalResult
    timings_ms: SearchTimings


def translation_model() -> Translation | None:
    configured = os.environ.get("KNOWLEDGE_TRANSLATION_MODEL", "").strip()
    if not configured:
        return None
    try:
        model_id = TypeAdapter(ModelId).validate_python(configured)
        model = create_model(model_id, load_model_environment())
    except (ValidationError, MissingModelEnvironmentError):
        return None

    async def translate(query: str, languages: tuple[str, ...]) -> str:
        result = await model.ainvoke(
            [
                SystemMessage(
                    content="Translate the input query to each requested language for document retrieval. Preserve numbers, standards and identifiers. Return only the translated search text, one line per target language."
                ),
                HumanMessage(
                    content=json.dumps(
                        {"query": query, "languages": languages}, ensure_ascii=False
                    )
                ),
            ]
        )
        return result.text.strip()

    return translate


class TranslationUnconfigured(Exception):
    pass


def _elapsed(start: float) -> float:
    return round((perf_counter() - start) * 1000, 2)


async def execute(request: KnowledgeSearchRequest) -> KnowledgeSearchResponse:
    original = request.query
    translated = original
    started = perf_counter()
    start = perf_counter()
    if request.cross_languages:
        translate = translation_model()
        if translate is None:
            raise TranslationUnconfigured
        try:
            async with asyncio.timeout(12):
                candidate = (await translate(original, request.cross_languages)).strip()
            if 0 < len(candidate) <= 2000:
                translated = candidate
        except Exception:
            # Translation is optional once a service is configured. The original
            # query remains useful when a provider failure or timeout occurs.
            pass
    translation_ms = _elapsed(start)

    start = perf_counter()
    authority = KnowledgeSearchClient()
    snapshot = await authority.open_publication_snapshot(
        ResearchOpenRequest(
            scope=AllActiveGlobalScope(kind="all_active_global"),
            correlation=SafeSearchCorrelation(
                thread_id="knowledge-library",
                run_id=str(uuid4()),
                task_tool_call_id="search",
            ),
        )
    )
    snapshot_ms = _elapsed(start)
    async with open_direct_retrieval() as engine:
        start = perf_counter()
        metadata_failures = ()
        if request.metadata is not None:
            selection = request.metadata.model_copy(update={"target": request.target})
            metadata = await search_metadata(
                engine, snapshot, selection, all_matches=True
            )
            accepted = {item.canonical_revision_id for item in metadata.hits}
            snapshot = snapshot.model_copy(
                update={
                    "members": [
                        member
                        for member in snapshot.members
                        if member.canonical_revision_id in accepted
                    ],
                }
            )
            metadata_failures = metadata.failures
        metadata_ms = _elapsed(start)

        start = perf_counter()
        (result,) = await engine.search(
            snapshot,
            SearchInput(
                queries=(translated,),
                target=request.target,
                group_by_document=request.group_by_document,
                limit=request.limit,
                minimum_score=request.minimum_score,
            ),
            request.mode,
        )
        if metadata_failures:
            result = result.model_copy(
                update={
                    "status": "partial" if result.hits else "unavailable",
                    "failures": metadata_failures + result.failures,
                }
            )
        retrieval_ms = _elapsed(start)
    return KnowledgeSearchResponse(
        result=result,
        timings_ms=SearchTimings(
            snapshot=snapshot_ms,
            translation=translation_ms,
            metadata=metadata_ms,
            retrieval=retrieval_ms,
            total=_elapsed(started),
        ),
    )


def _error(category: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"category": category}}, status)


async def search(request: Request) -> JSONResponse:
    if (
        not has_expected_control_host(request)
        or request.url.query
        or len(request.headers.getlist("host")) != 1
    ):
        return _error("knowledge_invalid_request", 400)
    token = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
    if (
        not token
        or len(request.headers.getlist("authorization")) != 1
        or not compare_digest(bearer_token(request.headers.get("authorization")), token)
    ):
        return _error("knowledge_forbidden", 403)
    try:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > _MAX_REQUEST_BYTES:
                return _error("knowledge_invalid_request", 413)
            body.extend(chunk)
        command = KnowledgeSearchRequest.model_validate_json(body)
    except ValidationError:
        return _error("knowledge_invalid_request", 422)
    try:
        async with asyncio.timeout(40):
            response = await execute(command)
        return JSONResponse(response.model_dump(mode="json", by_alias=True))
    except TranslationUnconfigured:
        return _error("knowledge_translation_unconfigured", 503)
    except (TimeoutError, KnowledgeSearchClientError, OSError, ValueError):
        return _error("knowledge_search_unavailable", 503)


routes = [
    Route("/knowledge/search", search, methods=["POST"]),
    Route("/knowledge/diagnostics", search, methods=["POST"]),
]
