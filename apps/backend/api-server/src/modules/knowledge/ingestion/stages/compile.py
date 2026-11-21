"""Build all selected document products before the publisher can see them."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterable, Iterator

from pydantic import TypeAdapter

from src.modules.knowledge.composition import EmbeddingPort
from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationPlan,
    CompilationRecord,
    CompilationTemplate,
    DocumentProduct,
    RecordRole,
)
from src.modules.knowledge.ingestion.compilation.drafts import DraftRecord, materialize
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.compilation.outline import document_outline
from src.modules.knowledge.ingestion.compilation.tree import summarize_tree
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentFailed, EnrichmentProvider

_DRAFTS = TypeAdapter(tuple[DraftRecord, ...])
_MAPPED_ROLES: dict[str, RecordRole] = {
    "graph": "entity",
    "mindmap": "branch",
    "timeline": "event",
    "wiki": "wiki_section",
    "claims": "claim",
}
_SOURCE_FORMAT = (
    "Return a JSON array of records. Each record has key, title, text, and anchors. "
    "Use stable descriptive keys, never a batch-local number. Each anchor has chunk_id "
    "from the supplied input and optionally a continuous verbatim quote and its character start. "
    "Never invent a source or a quote. Return [] when there are no supported records."
)
_PROMPTS: dict[RecordRole, str] = {
    "entity": "Extract the named concepts and entities. Include category for the entity type.",
    "relation": (
        "Extract relationships explicitly stated between the supplied entities. Include source and target "
        "as their exact keys and category as the relationship type. Give each relationship its own anchors."
    ),
    "branch": (
        "Map the subject into a hierarchy of topics and subtopics. Include parent as the key "
        "of a record in this response. Include the full topic path in the key and anchors for each branch."
    ),
    "event": (
        "Extract dated events. Include date_text as the original date expression and iso_date "
        "as YYYY, YYYY-MM or YYYY-MM-DD at the precision of the source. Omit iso_date for relative or ambiguous dates."
    ),
    "sequence": (
        "Extract explicitly stated temporal ordering between the supplied events. Include source and "
        "target referencing the event keys. Anchor the stated order separately from the events."
    ),
    "wiki_section": (
        "Draft encyclopedic Markdown sections grouped by page. Include page as the article title, "
        "title as a section heading, and links as titles of related pages. Anchor each section."
    ),
    "claim": (
        "Extract independent factual statements. Preserve quantities, units, conditions and exceptions. "
        "Add a short continuous verbatim quote that directly supports each complete statement."
    ),
}


class CompilationFailed(RuntimeError):
    pass


def packs[T](items: Iterable[T], size: int) -> Iterator[tuple[T, ...]]:
    batch: list[T] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield tuple(batch)
            batch.clear()
    if batch:
        yield tuple(batch)


def _inputs(
    chunks: tuple[KnowledgeChunk, ...],
    budget: int,
) -> Iterator[tuple[dict[str, object], ...]]:
    batch: list[dict[str, object]] = []
    used = 0
    for chunk in chunks:
        size = max(200, (budget - 150) // 4)
        for start in range(0, len(chunk.content), size):
            value = chunk.content[start : start + size]
            if not value.strip():
                continue
            cost = len(value.encode()) + 150
            if batch and used + cost > budget:
                yield tuple(batch)
                batch = []
                used = 0
            batch.append({"chunk_id": str(chunk.chunk_id), "start": start, "text": value})
            used += cost
    if batch:
        yield tuple(batch)


class DocumentCompiler:
    def __init__(
        self,
        provider: EnrichmentProvider,
        embeddings: EmbeddingPort,
        *,
        workers: int = 8,
        timeout: float = 90,
    ) -> None:
        self.provider = provider
        self.embeddings = embeddings
        self.workers = workers
        self.timeout = timeout
        self.slots = asyncio.Semaphore(workers)

    async def _generate(self, template: CompilationTemplate, instruction: str, passage: str) -> str:
        prompt = f"{instruction}\nUse language {template.language}.\n{template.prompt}"
        async with self.slots, asyncio.timeout(self.timeout):
            result = await self.provider.extract(template.model, prompt, passage, images=())
        result = result.strip()
        if result.startswith("```json\n") and result.endswith("\n```"):
            result = result.removeprefix("```json\n").removesuffix("\n```")
        if len(result) > 256_000:
            raise ValueError("compiler output too large")
        return result

    async def _draft(
        self,
        template: CompilationTemplate,
        role: RecordRole,
        sources: tuple[dict[str, object], ...],
        *,
        endpoints: tuple[DraftRecord, ...] = (),
    ) -> tuple[DraftRecord, ...]:
        prompt = f"{_SOURCE_FORMAT}\n{_PROMPTS[role]}"
        payload = json.dumps(
            {
                "source_chunks": sources,
                "named_endpoints": tuple(
                    {"key": item.key, "title": item.title} for item in endpoints
                ),
            },
            ensure_ascii=False,
        )
        return _DRAFTS.validate_json(await self._generate(template, prompt, payload))

    async def _map(
        self,
        template: CompilationTemplate,
        chunks: tuple[KnowledgeChunk, ...],
    ) -> tuple[tuple[RecordRole, DraftRecord], ...]:
        role = _MAPPED_ROLES[template.kind]
        edge_role: RecordRole | None = (
            "relation" if role == "entity" else "sequence" if role == "event" else None
        )
        budget = max(1024, template.context_tokens // 2 - len(template.prompt.encode()) - 700)

        async def consume(
            batch: tuple[dict[str, object], ...],
        ) -> tuple[tuple[RecordRole, DraftRecord], ...]:
            nodes = await self._draft(template, role, batch)
            result = tuple((role, item) for item in nodes)
            if edge_role is None or len(nodes) < 2:
                return result
            edges = await self._draft(template, edge_role, batch, endpoints=nodes)
            return result + tuple((edge_role, item) for item in edges)

        result: list[tuple[RecordRole, DraftRecord]] = []
        for group in packs(_inputs(chunks, budget), self.workers):
            async with asyncio.TaskGroup() as tasks:
                calls = [tasks.create_task(consume(batch)) for batch in group]
            for call in calls:
                result.extend(call.result())
        return tuple(result)

    async def run(
        self,
        scope: SourceScope,
        chunks: tuple[KnowledgeChunk, ...],
        plan: CompilationPlan,
    ) -> tuple[DocumentProduct, ...]:
        products = []
        for template in plan.templates:
            try:
                records: tuple[CompilationRecord, ...]
                if template.kind == "page_index":
                    records = document_outline(scope, chunks)
                elif template.kind == "tree":
                    records = await summarize_tree(
                        scope,
                        chunks,
                        template,
                        self.embeddings,
                        self._generate,
                    )
                else:
                    records = materialize(
                        template.kind, scope, chunks, await self._map(template, chunks)
                    )
                products.append(
                    DocumentProduct(
                        knowledge_base_id=scope.knowledge_base_id,
                        document_id=scope.document_id,
                        source_revision_id=scope.source_revision_id,
                        canonical_revision_id=scope.canonical_revision_id,
                        template=template,
                        compiler_version=plan.compiler_version,
                        records=records,
                    )
                )
            except (TimeoutError, ValueError, EnrichmentFailed, ExceptionGroup) as error:
                raise CompilationFailed(f"{template.kind} compilation failed") from error
        return tuple(products)
