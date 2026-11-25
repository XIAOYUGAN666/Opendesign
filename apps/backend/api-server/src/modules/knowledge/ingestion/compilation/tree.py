from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from itertools import pairwise
from math import ceil, floor, sqrt
from uuid import UUID, uuid5

from pydantic import TypeAdapter

from src.modules.knowledge.composition import EmbeddingBatch, EmbeddingInput
from src.modules.knowledge.ingestion.compilation.contracts import (
    Body,
    CompilationRecord,
    CompilationTemplate,
    Title,
)
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk

_SUMMARY = TypeAdapter(tuple[Title, Body])
_INSTRUCTION = (
    "Summarize supplied document sections without adding facts. Preserve conditions, exceptions, "
    'quantities and units. Return exactly the JSON array ["title","summary"].'
)


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    lengths = sqrt(sum(v * v for v in left) * sum(v * v for v in right))
    return sum(x * y for x, y in zip(left, right, strict=True)) / lengths if lengths else 0


def _segments(adjacent: tuple[float, ...], start: int, end: int) -> tuple[tuple[int, int], ...]:
    if end - start < 3:
        return tuple((i, i + 1) for i in range(start, end))
    values = adjacent[start : end - 1]
    ordered = sorted(values)
    rank = (len(ordered) - 1) / 4
    fraction = rank - floor(rank)
    threshold = ordered[floor(rank)] * (1 - fraction) + ordered[ceil(rank)] * fraction
    cuts = (start, *(start + i + 1 for i, value in enumerate(values) if value < threshold), end)
    return tuple(pairwise(cuts))


async def summarize_tree(
    scope: SourceScope,
    chunks: tuple[KnowledgeChunk, ...],
    template: CompilationTemplate,
    embed_sections: Callable[[tuple[EmbeddingInput, ...]], Awaitable[EmbeddingBatch]],
    generate: Callable[[CompilationTemplate, str, str], Awaitable[str]],
) -> tuple[CompilationRecord, ...]:
    leaves = tuple(chunk for chunk in chunks if chunk.content.strip())
    if not leaves:
        return ()
    vectors: list[tuple[float, ...]] = []
    for index in range(0, len(leaves), 32):
        partition = leaves[index : index + 32]
        inputs = tuple(
            EmbeddingInput(str(item.chunk_id), text=item.content[:2048]) for item in partition
        )
        batch = await embed_sections(inputs)
        if any(item.id not in batch.vectors for item in inputs):
            raise ValueError("RAPTOR cluster embeddings unavailable")
        vectors.extend(batch.vectors[item.id] for item in inputs)
    adjacent = tuple(_cosine(left, right) for left, right in pairwise(vectors))
    root_key = "root"
    root_id = uuid5(scope.canonical_revision_id, "tree/root")
    clusters = _segments(adjacent, 0, len(leaves))
    frontier = [(start, end, root_id) for start, end in clusters]
    sources = tuple(scope.anchor(chunk) for chunk in leaves)
    output: list[CompilationRecord] = []
    budget = max(800, template.context_tokens // 2 - len(template.prompt.encode()) - 600)

    async def summarize(start: int, end: int, parent_id: UUID) -> CompilationRecord:
        key = f"{start}:{end}"
        length = max(32, budget // (4 * (end - start)))
        text = json.dumps([leaf.content[:length] for leaf in leaves[start:end]], ensure_ascii=False)
        title, description = _SUMMARY.validate_json(await generate(template, _INSTRUCTION, text))
        return CompilationRecord(
            id=uuid5(scope.canonical_revision_id, f"tree/{key}"),
            role="summary",
            key=key,
            title=title,
            text=description,
            ordinal=leaves[start].ordinal,
            parent_id=parent_id,
            sources=sources[start:end],
        )

    position = 0
    while position < len(frontier):
        group = frontier[position : position + 8]
        position += len(group)
        async with asyncio.TaskGroup() as tasks:
            calls = [
                tasks.create_task(summarize(start, end, parent)) for start, end, parent in group
            ]
        for (start, end, _), call in zip(group, calls, strict=True):
            record = call.result()
            output.append(record)
            children = _segments(adjacent, start, end)
            if len(children) > 1:
                frontier.extend((a, b, record.id) for a, b in children if b - a > 1)
    summaries = tuple(item.text for item in output if item.parent_id == root_id)
    if len(summaries) == 1:
        title, description = output[0].title, summaries[0]
    else:
        limit = max(24, budget // (4 * len(summaries)))
        text = json.dumps([value[:limit] for value in summaries], ensure_ascii=False)
        title, description = _SUMMARY.validate_json(await generate(template, _INSTRUCTION, text))
    return (
        CompilationRecord(
            id=root_id,
            role="summary",
            key=root_key,
            title=title,
            text=description,
            ordinal=leaves[0].ordinal,
            sources=sources,
        ),
        *output,
    )
