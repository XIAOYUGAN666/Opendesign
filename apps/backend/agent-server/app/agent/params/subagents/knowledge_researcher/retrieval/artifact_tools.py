from __future__ import annotations

import asyncio
import json
import re
from collections import OrderedDict
from itertools import zip_longest
from pathlib import PurePath
from typing import Literal
from weakref import WeakValueDictionary

from langchain_core.tools import StructuredTool
from pydantic import Field, model_validator

from app.agent.params.subagents.knowledge_researcher.contracts_generated import ChunkReadTarget

from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import (
    ArtifactRetrieval,
    ArtifactSearch,
    DocumentOutline,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    QDRANT_ERRORS,
    hit,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import (
    EvidenceRead,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import block_types, exact, libraries
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    ExactLocation,
    IntegerRange,
    Query,
    RetrievalFailure,
    RetrievalModel,
    RetrievalResult,
    SearchInput,
    SearchTarget,
)


class LocatedEvidenceRead(EvidenceRead):
    targets: tuple[ChunkReadTarget, ...] = Field(default=(), max_length=8)
    locations: tuple[ExactLocation, ...] = Field(default=(), max_length=8)

    @model_validator(mode="after")
    def require_address(self):
        if not (self.targets or self.locations):
            raise ValueError("supply chunk targets or exact source locations")
        return self


_CAPTION = re.compile(r"(表|TABLE|图|FIG(?:URE)?\.?)(\d+(?:[.-]\d+)+)")
_EDITION_SUFFIX = re.compile(r"\((?:\d{4}年?(?:版|修订版)?|第?\d+版)\)$")
_IMAGE_TYPES = frozenset({"image", "figure", "picture"})


class VisualSearch(RetrievalModel):
    query: Query
    target: SearchTarget = Field(default_factory=SearchTarget)
    media_types: tuple[Literal["image", "table", "chart", "formula"], ...] = Field(
        default=("image", "table", "chart", "formula"),
        min_length=1,
        max_length=4,
    )


async def search_visual(
    artifacts: ArtifactRetrieval, request: VisualSearch
) -> RetrievalResult:
    snapshot = await artifacts.evidence.snapshot()
    engine = artifacts.engine
    engine.require_current(snapshot)
    selected = libraries(snapshot, request.target)
    condition = block_types(request.media_types)

    async def lookup(library):
        try:
            points = await engine.ranked(
                library,
                request.target,
                request.query,
                "lexical",
                extra=(condition,),
            )
            return [
                row
                for rank, point in enumerate(points, 1)
                if (row := hit(point, library, rank, request.target)) is not None
            ], None
        except QDRANT_ERRORS:
            return [], RetrievalFailure(
                knowledge_base_id=library.id, code="qdrant_unavailable"
            )

    groups = await asyncio.gather(*(lookup(library) for library in selected))
    failures = tuple(issue for _, issue in groups if issue is not None)
    return RetrievalResult(
        query=request.query,
        hits=tuple(row for items, _ in groups for row in items)[:12],
        failures=failures,
        status=("unavailable" if len(failures) == len(selected) else "partial")
        if failures
        else "complete",
    )


def artifact_tools(owner: ArtifactRetrieval) -> tuple[StructuredTool, ...]:
    output = []
    located = OrderedDict()
    original_reads = OrderedDict()
    read_locks = WeakValueDictionary()

    async def locate_named_source(snapshot, location, *, result=None, visual_abbreviation=False):
        if result is None:
            result = await owner.engine.locate(snapshot, location)
        name = location.document_name
        if (result.status != "complete" or result.hits or not name or PurePath(name).suffix
                or not (location.physical_pages or location.clause_number)):
            return result
        candidates = await owner.engine.locate(snapshot, location.model_copy(update={"document_name": None}))
        hits = tuple(hit for hit in candidates.hits
                     if exact(PurePath(hit.document_name or "").stem) == exact(name))
        if candidates.status != "complete":
            return candidates.model_copy(update={"hits": ()})
        if not hits and visual_abbreviation and len(exact(name)) >= 4:
            abbreviation = exact(name)

            def matches(title):
                title = exact(title or "")
                if not title.startswith(abbreviation[:2]):
                    return False
                remaining = iter(title[2:])
                return all(character in remaining for character in abbreviation[2:])

            hits = tuple(hit for hit in candidates.hits if matches(hit.document_name))
        return candidates.model_copy(update={"hits": hits}) if len({hit.document_id for hit in hits}) == 1 else result

    async def resolve_location(snapshot, location, visuals):
        if (location.document_name and location.standard_number
                and exact(PurePath(location.document_name).stem) == exact(location.standard_number)):
            location = location.model_copy(update={"document_name": None})
        if visuals and _CAPTION.fullmatch(exact(location.block_type or "")):
            location = location.model_copy(update={
                "section_title": location.section_title or location.block_type, "block_type": "image",
            })
        result = await owner.engine.locate(snapshot, location)
        if result.hits or result.status != "complete":
            return result
        # A caption identifier sometimes arrives in the clause or section input.
        # The published index stores numeric clauses and typed figure/table chunks.
        for field in ("clause_number", "section_title"):
            label = exact(getattr(location, field) or "")
            caption = _CAPTION.fullmatch(label)
            if not caption:
                continue
            number = caption[2]
            if caption[1] in {"表", "TABLE"}:
                if location.block_type not in (None, "table"):
                    return result
                clause = location.clause_number if field == "section_title" else None
                narrowed = location.model_copy(update={field: None, "block_type": "table",
                                                       "clause_number": clause or number.split("-")[0]})
                candidates = await locate_named_source(snapshot, narrowed)
                pattern = re.compile(re.escape(label) + r"(?![.\d-])")
                hits = tuple(hit for hit in candidates.hits if pattern.search(exact(hit.excerpt)))
                if hits or candidates.status != "complete":
                    return candidates.model_copy(update={"hits": hits})
                # A table sequence is independent of its containing section, and
                # published chunks can contain multiple tables and paragraphs.
                name = location.document_name
                short_name = bool(name and not PurePath(name).suffix)
                scope = location.model_copy(update={
                    field: None, "block_type": None, "clause_number": clause,
                    "document_name": None if short_name else name,
                })
                result, = await owner.engine.search(snapshot, SearchInput(
                    queries=(f"{caption[1]} {number}",), target=scope.target, limit=16,
                ), "lexical", location=scope)
                matching = tuple(hit for hit in result.hits if not short_name or exact(PurePath(hit.document_name).stem) == exact(name))
                if short_name and len({hit.document_id for hit in matching}) != 1:
                    matching = ()
                found = tuple(hit for hit in matching if pattern.search(exact(hit.excerpt)))
                if not matching and name and result.status == "complete":
                    filename = PurePath(name)
                    stem = exact(filename.stem)
                    if not stem or _EDITION_SUFFIX.search(stem):
                        return result.model_copy(update={"hits": ()})
                    result, = await owner.engine.search(snapshot, SearchInput(
                        queries=(f"{filename.stem} {caption[1]} {number}",), target=scope.target, limit=16,
                    ), "lexical", location=scope.model_copy(update={"document_name": None}))
                    qualified = tuple(hit for hit in result.hits if (
                        _EDITION_SUFFIX.sub("", exact(PurePath(hit.document_name).stem)) == stem
                        and (not filename.suffix or PurePath(hit.document_name).suffix.casefold() == filename.suffix.casefold())
                    ))
                    if result.status != "complete" or len({hit.document_id for hit in qualified}) != 1:
                        return result.model_copy(update={"hits": ()})
                    return result.model_copy(update={
                        "hits": tuple(hit for hit in qualified if pattern.search(exact(hit.excerpt))),
                    })
                if not found and (name or scope.canonical_revision_id or len(scope.target.document_ids) == 1):
                    found = tuple(hit for hit in matching if "table" in hit.block_type)[:3]
                return result.model_copy(update={"hits": found})
            if visuals and location.physical_pages and location.block_type in (None, "figure", "picture", "image"):
                # These are page images for visual inspection. The figure number
                # is established by reading its caption, never by this fallback.
                location = location.model_copy(update={field: None, "block_type": "image"})
                return await locate_named_source(snapshot, location, visual_abbreviation=True)
            if visuals and not location.physical_pages and location.block_type in (None, *_IMAGE_TYPES):
                # A figure caption can be part of the source image. Nearby text
                # that mentions the figure gives us pages to inspect.
                reference = location.model_copy(update={field: None, "clause_number": number, "block_type": None})
                mentions = await locate_named_source(snapshot, reference)
                if mentions.status != "complete":
                    return mentions.model_copy(update={"hits": ()})
                pattern = re.compile(re.escape(label) + r"(?![.\d])")
                pages = dict.fromkeys(
                    (hit.canonical_revision_id, source.physical_page)
                    for hit in mentions.hits if pattern.search(exact(hit.excerpt))
                    for source in hit.source_locations if source.kind == "page"
                )
                image_matches = await asyncio.gather(*(
                    owner.engine.locate(snapshot, location.model_copy(update={
                        field: None, "document_name": None, "block_type": "image",
                        "canonical_revision_id": revision,
                        "physical_pages": IntegerRange(first=page, last=page),
                    }))
                    for revision, page in list(pages)[:6]
                ))
                hits = {hit.point_id: hit for match in image_matches for hit in match.hits}
                failures = tuple(failure for match in image_matches for failure in match.failures)
                return result.model_copy(update={
                    "hits": tuple(hits.values()), "failures": failures,
                    "status": ("partial" if hits else "unavailable") if failures else "complete",
                })
        return await locate_named_source(
            snapshot, location, result=result,
            visual_abbreviation=bool(visuals and location.physical_pages and location.block_type in _IMAGE_TYPES),
        )

    async def locate_for_read(snapshot, location, visuals):
        key = (snapshot.id, location.model_dump_json(), visuals)
        if key not in located:
            result = await resolve_location(snapshot, location, visuals)
            if result.status != "complete":
                return result
            located[key] = result
            if len(located) > 64:
                located.popitem(last=False)
        return located[key]

    async def read_targets(snapshot, request, visuals):
        key = (snapshot.id, request.raw, request.neighbors, visuals)
        identifiers = tuple(dict.fromkeys(target.model_dump_json() for target in request.targets))
        lock = read_locks.setdefault((key, tuple(sorted(identifiers))), asyncio.Lock())
        async with lock:
            cached = {identifier: original_reads[key, identifier] for identifier in identifiers
                      if (key, identifier) in original_reads}
            if cached:
                evidence_ids = tuple(dict.fromkeys(
                    chunk["evidence_id"] for item in cached.values()
                    for chunk in (item["primary"], *item["neighbors"]) if chunk["evidence_id"]
                ))
                current = {record.evidence_id for record in await owner.evidence.validate(evidence_ids)}
                if not evidence_ids or current != set(evidence_ids):
                    for identifier in cached:
                        original_reads.pop((key, identifier), None)
                    cached.clear()
            missing = {target.model_dump_json(): target for target in request.targets
                       if target.model_dump_json() not in cached}
            if missing:
                result = await owner.evidence.read(request.model_copy(update={"targets": tuple(missing.values())}), visuals=visuals)
                if result["status"] != "ok":
                    return result
                fetched = dict(zip(missing, result["items"], strict=True))
                for identifier, item in fetched.items():
                    if "primary" in item:
                        original_reads[key, identifier] = item
            else:
                fetched = {}
            items = [cached[identifier] if identifier in cached else fetched[identifier] for identifier in identifiers]
            while len(original_reads) > 96:
                original_reads.popitem(last=False)
        return {"status": "ok", "items": items}

    async def read_original(request: LocatedEvidenceRead, *, visuals=False):
        snapshot = await owner.evidence.snapshot()
        if not request.locations:
            return await read_targets(snapshot, request, visuals)
        locations = {location.model_dump_json(): location for location in request.locations}
        matches = await asyncio.gather(
            *(locate_for_read(snapshot, location, visuals) for location in locations.values())
        )
        targets = {target.model_dump_json(): target for target in request.targets}
        omitted = set()
        for batch in zip_longest(*(result.hits for result in matches)):
            for index, hit in enumerate(batch):
                if hit is None:
                    continue
                target = ChunkReadTarget(
                    chunk_id=hit.chunk_id,
                    canonical_revision_id=hit.canonical_revision_id,
                    source_revision_id=hit.source_revision_id,
                )
                key = target.model_dump_json()
                if key in targets or len(targets) < 8:
                    targets.setdefault(key, target)
                else:
                    omitted.add(index)
        unresolved = []
        for index, (location, result) in enumerate(zip(locations.values(), matches, strict=True)):
            if result.status != "complete" or not result.hits or index in omitted:
                unresolved.append({
                    "location": location.model_dump(mode="json", exclude_defaults=True),
                    "status": result.status if result.status != "complete"
                    else "refine_location" if index in omitted else "no_match",
                })
        if not targets:
            return {"status": "location_unresolved", "items": [], "unresolved_locations": unresolved}
        result = await read_targets(
            snapshot,
            EvidenceRead(targets=tuple(targets.values()), raw=request.raw, neighbors=request.neighbors),
            visuals,
        )
        return result | {"unresolved_locations": unresolved} if unresolved else result

    def tool(name, description, schema, action):
        async def invoke(**kwargs):
            return await action(schema.model_validate(kwargs))

        output.append(
            StructuredTool.from_function(
                name=name,
                description=description,
                coroutine=invoke,
                args_schema=schema,
                handle_tool_error=True,
            )
        )

    for name, description, kind in (
        ("navigate_tree", "按主题浏览知识库导航树以及每个分支中的文档。", "navigation"),
        ("navigate_structure", "按问题查找文档 PageIndex 中相关章节。", "page_index"),
        ("navigate_mindmap", "按主题定位思维导图节点和分支。", "mindmap"),
        ("search_timeline", "按事件和日期查询，保留原文日期表达和精度。", "timeline"),
        ("wiki_query", "全文搜索已发布的 Wiki 页，或按 slug 打开关联页。", "wiki"),
    ):

        async def navigate(request, kind=kind):
            return await owner.search(kind, request)

        tool(name, description, ArtifactSearch, navigate)

    for name, description, kind in (
        (
            "list_document_outline",
            "按原文顺序分页展开指定文档的 PageIndex。",
            "page_index",
        ),
        (
            "graph_doc_outline",
            "分页查看指定文档中的实体、关系及每条关系的原文位置。",
            "graph",
        ),
    ):

        async def outline(request, kind=kind):
            return await owner.outline(request, kind)

        tool(name, description, DocumentOutline, outline)

    tool(
        "graph_explore",
        "匹配实体并沿图谱关系展开两跳，逐条返回关系出处。",
        ArtifactSearch,
        owner.graph,
    )
    tool(
        "search_compiled_claims",
        "先查切块，再查编译陈述。原文引句逐项校验后才成为证据。",
        ArtifactSearch,
        owner.claims,
    )
    tool(
        "read_evidence",
        "回读原文和可选邻块。已知完整文件名或标准号及原页、条款时，可在 locations 直接定位并精读；已知切块锚点时使用 targets。",
        LocatedEvidenceRead,
        read_original,
    )

    async def visual_candidates(request):
        return (await search_visual(owner, request)).model_dump(mode="json")

    async def read_visual(request):
        result = await read_original(request, visuals=True)
        sources = [
            item["primary"] for item in result.get("items", ()) if "primary" in item
        ]
        media = [item for item in sources if item["visuals"]]
        result["media_status"] = "original_images" if media else "text_only"
        return json.dumps(result, ensure_ascii=False), {
            "locators": [locator for item in media for locator in item["locators"]],
            "visuals": [ref for item in media for ref in item["visuals"]],
        }

    tool(
        "search_visual",
        "用图注、表中文字和 OCR 等搜索原始图表所在切块。",
        VisualSearch,
        visual_candidates,
    )

    async def read_visual_tool(**kwargs):
        return await read_visual(LocatedEvidenceRead.model_validate(kwargs))

    output.append(
        StructuredTool.from_function(
            name="read_visual",
            description="回读同版图表原件、表头和图注。可用切块 targets，或用 locations 指定完整文件名、原页和图表类型直接定位精读。",
            coroutine=read_visual_tool,
            args_schema=LocatedEvidenceRead,
            response_format="content_and_artifact",
            handle_tool_error=True,
        )
    )
    return tuple(output)
