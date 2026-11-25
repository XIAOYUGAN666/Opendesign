import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient
from qdrant_client import models as q

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    ChunkAddress,
    ChunkReadItem,
    ChunkReadResult,
    ChunkReadTarget,
    CompilationRecord,
    DocumentArtifactRecord,
    DocumentArtifactsPage,
    EvidenceLocator,
    EvidenceValidity,
    OriginalChunkView,
    PageLocation,
    PublishedLibraryArtifactView,
    SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import (
    artifact_tools,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import (
    ArtifactRetrieval,
    ArtifactSearch,
    DocumentOutline,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    DirectRetrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import (
    EvidenceRead,
    EvidenceSession,
)
from tests.agent.test_knowledge_direct_retrieval import (
    Embeddings,
    library,
    member,
    payload,
    snapshot,
)


class Authority:
    def __init__(self, documents):
        self.stale = set()
        self.documents = {item.canonical_revision_id: item for item in documents}
        self.reads = []

    async def read_chunks(self, context_id, request):
        self.reads.append((context_id, request))
        if context_id in self.stale:
            raise KnowledgeSearchClientError("research_context_stale")
        responses = []
        for target in request.targets:
            reference = ChunkAddress(
                canonical_revision_id=target.canonical_revision_id,
                source_revision_id=target.source_revision_id,
                chunk_id=target.chunk_id,
            )
            member = self.documents[target.canonical_revision_id]
            original = "设计条件 5 kN，适用范围另见附录。"
            end = target.end.root if target.end is not None else len(original)
            text = original[target.start : end]
            locator = EvidenceLocator(
                canonical_revision_id=target.canonical_revision_id,
                block_id=uuid4(),
                location=PageLocation(kind="page", physical_page=4),
            )
            primary = OriginalChunkView(
                **reference.model_dump(),
                document_id=member.document_id,
                knowledge_base_id=member.knowledge_base_id,
                text=text,
                text_format="plain",
                start=target.start,
                end=end,
                original=True,
                locators=[locator],
                source_locations=[locator.location],
            )
            if target.quote is not None and target.quote.root != text:
                primary = None
            responses.append(ChunkReadItem(address=reference, primary=primary))
        return ChunkReadResult(items=responses)

    async def validate(self, context_id, request):
        return EvidenceValidity(status="valid", context_id=context_id, expires_at=None)


async def test_original_read_validates_each_span_and_recovers_unanchored_quotes():
    index = library("ranges")
    document = member(index)

    class StrictAuthority(Authority):
        async def read_chunks(self, context_id, request):
            for target in request.targets:
                assert target.quote is None or target.end is not None
                assert target.end is None or target.end.root > target.start
            return await super().read_chunks(context_id, request)

    async def published():
        return snapshot((index,), (document,))

    evidence = EvidenceSession(StrictAuthority((document,)), published, SafeSearchCorrelation())
    address = {"chunk_id": uuid4(), "canonical_revision_id": document.canonical_revision_id,
               "source_revision_id": document.source_revision_id}
    result = await evidence.read(EvidenceRead(targets=[
        address | {"start": 5, "quote": "5 kN"},
        address | {"start": 9, "end": 5},
        address | {"quote": "5 kN"},
    ]))
    exact, invalid, fallback = result["items"]
    assert exact["primary"]["text"] == "5 kN"
    assert invalid["status"] == "invalid_range"
    assert fallback["primary"]["text"] == "设计条件 5 kN，适用范围另见附录。"


async def test_overlapping_reads_keep_validated_cache_hits_during_eviction():
    index = library("parallel-reads")
    document = member(index)
    current = snapshot((index,), (document,))
    validating = asyncio.Event()
    release = asyncio.Event()

    class PausedValidation(Authority):
        async def validate(self, context_id, request):
            validating.set()
            await release.wait()
            return await super().validate(context_id, request)

    async def published():
        return current

    authority = PausedValidation((document,))
    session = EvidenceSession(authority, published, SafeSearchCorrelation())
    tools = artifact_tools(ArtifactRetrieval(SimpleNamespace(), session))
    read = next(tool.coroutine for tool in tools if tool.name == "read_evidence")
    targets = [{"chunk_id": uuid4(), "canonical_revision_id": document.canonical_revision_id,
                "source_revision_id": document.source_revision_id} for _ in range(97)]
    for offset in range(0, 96, 8):
        await read(targets=targets[offset:offset + 8])

    pending = asyncio.create_task(read(targets=targets[:1]))
    try:
        async with asyncio.timeout(2):
            await validating.wait()
            await read(targets=targets[-1:])
    finally:
        release.set()
    assert (await pending)["items"][0]["primary"]["chunkId"] == str(targets[0]["chunk_id"])
    assert len(authority.reads) == 13


async def test_evidence_ledger_tracks_actual_ranges_and_refreshes_only_withdrawn_sources():
    index = library("index")
    old, unchanged = member(index), member(index)
    new = old.model_copy(
        update={"canonical_revision_id": uuid4(), "source_revision_id": uuid4()}
    )
    initial, current = (
        snapshot((index,), (old, unchanged)),
        snapshot((index,), (new, unchanged)),
    )
    authority = Authority((old, unchanged))
    active = initial

    async def get():
        return active

    async def refresh():
        nonlocal active
        active = current
        return active

    correlation = SafeSearchCorrelation(
        thread_id="test", run_id="test", task_tool_call_id="call"
    )
    evidence = EvidenceSession(authority, get, correlation, refresh=refresh)
    old_chunk, stable_chunk = uuid4(), uuid4()
    first = ChunkReadTarget(
        chunk_id=old_chunk,
        canonical_revision_id=old.canonical_revision_id,
        source_revision_id=old.source_revision_id,
        start=0,
        end=4,
        quote="设计条件",
    )
    second = first.model_copy(
        update={
            "start": 5,
            "end": type(first.end).model_validate(9),
            "quote": type(first.quote).model_validate("5 kN"),
        }
    )
    stable = ChunkReadTarget(
        chunk_id=stable_chunk,
        canonical_revision_id=unchanged.canonical_revision_id,
        source_revision_id=unchanged.source_revision_id,
    )
    read = await evidence.read(EvidenceRead(targets=(first, second, stable)))
    identifiers = [item["primary"]["evidence_id"] for item in read["items"]]
    assert len(set(identifiers)) == 3
    bad = first.model_copy(
        update={"quote": type(first.quote).model_validate("错误引文")}
    )
    fallback = await evidence.read(EvidenceRead(targets=(bad,)))
    assert fallback["items"][0]["primary"]["text"].startswith("设计条件")
    assert authority.reads[-1][1].neighbors
    authority.stale.add(initial.id)
    result = await evidence.read(EvidenceRead(targets=(first, stable)))
    assert result["status"] == "requery_required"
    assert result["targets"][0]["chunkId"] == str(old_chunk)
    assert [item["primary"]["chunkId"] for item in result["items"]] == [
        str(stable_chunk)
    ]
    assert tuple(evidence.records) == (identifiers[-1],)
    assert (await evidence.validate(tuple(identifiers)))[0].evidence_id == identifiers[
        -1
    ]


def test_compilation_tools_are_separate_and_reuse_the_same_ledger():
    correlation = SafeSearchCorrelation(
        thread_id="test", run_id="test", task_tool_call_id="call"
    )
    owner = ArtifactRetrieval(None, EvidenceSession(None, None, correlation))
    names = {tool.name for tool in artifact_tools(owner)}
    assert names == {
        "navigate_tree",
        "navigate_structure",
        "list_document_outline",
        "graph_explore",
        "graph_doc_outline",
        "navigate_mindmap",
        "search_timeline",
        "wiki_query",
        "search_compiled_claims",
        "read_evidence",
        "search_visual",
        "read_visual",
    }


@pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1",
    reason="requires a disposable Qdrant service",
)
async def test_artifact_queries_respect_published_versions_and_find_graph_edges_two_hops():
    collection = f"knowledge_artifacts_{uuid4().hex}"
    endpoint = AsyncQdrantClient(url=os.environ["KNOWLEDGE_TEST_QDRANT_URL"])
    base = library(collection)
    active, withdrawn = member(base), member(base)
    built = snapshot((base,), (active,))
    current = built.model_copy(update={"artifacts": []})
    by_version = {}
    points = []
    correlation = SafeSearchCorrelation(
        thread_id="test", run_id="test", task_tool_call_id="call"
    )

    def add(kind, role, title, text, *, available=True, **extra):
        version, record = uuid4(), uuid4()
        if available:
            current.artifacts.append(
                PublishedLibraryArtifactView(
                    collection=collection,
                    encoding_id=base.encoding_id,
                    kind=kind,
                    knowledge_base_id=base.knowledge_base_id,
                    version_id=version,
                )
            )
        contents = {
            "version_id": version,
            "record_id": record,
            "title": title,
            "sections": [{"text": text, "sources": []}],
        }
        item = SimpleNamespace(
            version_id=version,
            record_id=record,
            model_dump=lambda **kwargs: contents.copy(),
        )
        by_version[version] = SimpleNamespace(content=item, markdown=text)
        points.append(
            q.PointStruct(
                id=str(version),
                vector={"dense": [1.0, 0.0]} if role == "entity" else {},
                payload={
                    "knowledge_base_id": str(base.knowledge_base_id),
                    "encoding_id": base.encoding_id,
                    "scope": "library",
                    "kind": kind,
                    "role": role,
                    "title": title,
                    "search_text": text,
                    "record_id": str(record),
                    "artifact_version_id": str(version),
                    **extra,
                },
            )
        )
        return str(record)

    async def active_snapshot():
        return current

    async def read_library(context_id, version_id, owner):
        assert context_id == current.id and owner == correlation
        return by_version[version_id]

    matching_outline = CompilationRecord(
        id=uuid4(), key="opening", title="Opening", ordinal=0, role="section"
    )
    for revision, record_id in ((active, matching_outline.id), (withdrawn, uuid4())):
        points.append(
            q.PointStruct(
                id=str(uuid4()),
                vector={"dense": [1.0, 0.0]},
                payload=payload(base, revision)
                | {
                    "kind": "page_index",
                    "search_text": "opening timber",
                    "role": "section",
                    "title": "Opening",
                    "record_id": str(record_id),
                },
            )
        )

    async def read_document(context_id, request):
        assert (
            context_id == current.id
            and request.canonical_revision_id == active.canonical_revision_id
        )
        if request.record_ids:
            assert request.record_ids == [matching_outline.id]
        return DocumentArtifactsPage(
            kinds=["page_index"],
            items=[
                DocumentArtifactRecord(kind="page_index", record=matching_outline),
            ],
        )

    add("wiki", "wiki_page", "Timber handbook", "timber practice", slug="timber")
    add(
        "wiki",
        "wiki_page",
        "Withdrawn timber",
        "timber timber practice",
        available=False,
        slug="timber",
    )
    add(
        "timeline",
        "event",
        "Timber publication",
        "timber publication",
        date="2025-03-01T00:00:00Z",
    )
    add(
        "timeline",
        "event",
        "Archived publication",
        "timber publication",
        date="2020-02-01T00:00:00Z",
    )
    entities = [
        add("graph", "entity", title, title)
        for title in ("Alder", "Birch", "Cedar", "Douglas")
    ]
    for order, (left, right) in enumerate(zip(entities, entities[1:])):
        add("graph", "relation", f"edge {order}", "relation", from_id=left, to_id=right)

    try:
        await endpoint.create_collection(
            collection,
            vectors_config={
                "dense": q.VectorParams(size=2, distance=q.Distance.COSINE),
            },
        )
        await endpoint.create_payload_index(
            collection,
            "search_text",
            field_schema=q.TextIndexParams(
                type=q.TextIndexType.TEXT,
                tokenizer=q.TokenizerType.MULTILINGUAL,
                scoring=True,
            ),
            wait=True,
        )
        await endpoint.upsert(collection, points, wait=True)
        authority = SimpleNamespace(
            library_artifact=read_library, document_artifacts=read_document
        )
        owner = ArtifactRetrieval(
            DirectRetrieval(endpoint, Embeddings()),
            EvidenceSession(authority, active_snapshot, correlation),
        )
        wiki = await owner.search("wiki", ArtifactSearch(query="timber"))
        assert [item["title"] for item in wiki["items"]] == ["Timber handbook"]
        slug = await owner.search("wiki", ArtifactSearch(slug="timber"))
        assert slug == wiki
        timeline = await owner.search(
            "timeline", ArtifactSearch(query="timber", date_from="2025-01-01")
        )
        assert [item["title"] for item in timeline["items"]] == ["Timber publication"]
        match = await owner.search("page_index", ArtifactSearch(query="opening"))
        assert [item["id"] for item in match["items"]] == [str(matching_outline.id)]
        outline = await owner.outline(
            DocumentOutline(document_id=active.document_id), "page_index"
        )
        assert outline["items"][0]["record"]["id"] == str(matching_outline.id)
        graph = await owner.graph(ArtifactSearch(query="Alder", limit=1))
        assert {item["title"] for item in graph["relations"]} == {"edge 0", "edge 1"}
        assert {item["title"] for item in graph["entities"]} == {
            "Alder",
            "Birch",
            "Cedar",
        }
    finally:
        if await endpoint.collection_exists(collection):
            await endpoint.delete_collection(collection)
        await endpoint.close()
