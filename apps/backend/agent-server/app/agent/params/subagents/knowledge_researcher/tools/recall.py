from uuid import UUID

from langchain.tools import ToolRuntime, tool

from app.agent.params.subagents.knowledge_researcher.contracts_generated import ChunkReadTarget
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceRead
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeDelivery
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun


@tool
async def recall_verified_items(
    original_run_id: UUID,
    original_task_id: str,
    item_ids: list[str],
    runtime: ToolRuntime[ResearchRun],
) -> dict:
    """按原任务标识取回 deferred_items，逐条检查来源是否仍在发布范围。"""
    run = runtime.context
    if not runtime.store or not run.correlation.thread_id or not 1 <= len(item_ids) <= 10 or len(original_task_id) > 128:
        return {"status": "unavailable"}
    previous = await runtime.store.aget(
        ("knowledge-evidence", run.correlation.thread_id.root),
        f"{original_run_id}:{original_task_id}",
    )
    if previous is None:
        return {"status": "unavailable"}
    original = KnowledgeDelivery.model_validate(previous.value["delivery"])
    wanted = set(item_ids)
    findings = [item for item in original.items if item.item_id in wanted]
    conflicts = [item for item in original.conflicts if item.item_id in wanted]
    positions = [position for item in conflicts for position in item.positions]
    source_ids = {identifier for item in (*findings, *positions) for identifier in item.evidence_ids}
    targets = tuple(
        ChunkReadTarget(
            canonical_revision_id=item.canonical_revision_id, source_revision_id=item.source_revision_id,
            chunk_id=item.chunk_id, start=item.start, end=item.end,
        )
        for item in original.citations if item.evidence_id in source_ids
    )
    for index in range(0, len(targets), 8):
        await run.evidence.read(EvidenceRead(targets=targets[index:index + 8], raw=True))
    verified = {item.evidence_id for item in await run.evidence.validate(tuple(source_ids))}
    current = [item for item in findings if set(item.evidence_ids) <= verified]
    disputed = [item for item in conflicts if all(set(position.evidence_ids) <= verified for position in item.positions)]
    for item in (*current, *(position for conflict in disputed for position in conflict.positions)):
        for identity in item.evidence_ids:
            run.supporting_items.setdefault(identity, set()).add(item.item_id)
        if item.calculation_id and item.calculation_id in previous.value["calculations"]:
            run.calculations[item.calculation_id] = previous.value["calculations"][item.calculation_id]
    covered = {item.item_id for item in (*current, *disputed)}
    transcript_ids = {item.source_text_id for item in (*current, *(position for conflict in disputed for position in conflict.positions))}
    return {
        "items": [item.model_dump(mode="json") for item in current],
        "conflicts": [item.model_dump(mode="json") for item in disputed],
        "source_texts": [source.model_dump(mode="json") for source in original.source_texts if source.id in transcript_ids],
        "requery": sorted(wanted - covered),
        "status": "partial" if wanted - covered else "complete",
    }
