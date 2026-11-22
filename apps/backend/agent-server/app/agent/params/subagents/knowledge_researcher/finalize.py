"""Finalize a bounded evidence packet from verified research state."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from pydantic import ValidationError
from langchain_core.messages import HumanMessage
from langchain_core.messages.utils import count_tokens_approximately

from app.agent.params.subagents.knowledge_researcher.schemas import (
    DeferredItem,
    EvidenceCitation,
    EvidenceConflict,
    EvidenceDraft,
    EvidenceGap,
    Finding,
    KnowledgeDelivery,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.tools.analysis import contains_value


def task_evidence_key(run_id, task_id) -> str:
    return f"{run_id}:{task_id}"


def _citation_quote(text, statements):
    """Keep a contiguous original excerpt around the passage used by the finding."""
    if len(text) <= 400:
        return text or None
    matcher = SequenceMatcher(b=text)
    best_start, best_size = 0, 0
    for statement in statements:
        matcher.set_seq1(statement)
        match = matcher.find_longest_match()
        if match.size > best_size:
            best_start, best_size = match.b, match.size
    start = min(max(0, best_start - max(0, 400 - best_size) // 2), len(text) - 400)
    return text[start:start + 400]


def _coefficient_value(item: Finding, original: str) -> Finding | None:
    """Recover a unitless coefficient only when its stated value matches an original passage."""
    if not item.unit or not item.unit.endswith("系数") or not isinstance(item.value, (int, float)):
        return None
    claim = "".join(unicodedata.normalize("NFKC", item.claim).split())
    source = "".join(unicodedata.normalize("NFKC", original).split())
    matcher = SequenceMatcher(a=claim, b=source, autojunk=False)
    relation = re.compile(rf"{re.escape(item.unit)}[^。；;]{{0,120}}?(?:为|等于|取)\s*([+-]?\d+(?:\.\d+)?)(?![.\d])(?=$|[。，；、,;)）”」])")
    for start, _, size in matcher.get_matching_blocks():
        for match in relation.finditer(claim[start:start + size]):
            if float(match[1]) == item.value:
                return item.model_copy(update={"unit": None})
    return None


async def finalize_delivery(state: dict, run: ResearchRun, store) -> KnowledgeDelivery:
    try:
        draft = EvidenceDraft.model_validate(state.get("structured_response") or {})
    except ValidationError:
        draft = EvidenceDraft()
    plan = run.plan(state)
    allowed = {item.item_id for item in plan}
    blocking = {item.item_id for item in plan if item.priority == "blocking"}
    draft_items = (*draft.items, *(position for conflict in draft.conflicts for position in conflict.positions))
    requested = tuple(dict.fromkeys(
        identifier for item in draft_items for identifier in item.evidence_ids
    )) or tuple(run.supporting_items)
    stop = run.stop_reason or "evidence_complete"
    try:
        records = await run.evidence.validate(requested)
    except KnowledgeSearchClientError as error:
        if error.code not in {"research_context_stale", "research_context_expired"}:
            raise
        await run.refresh()
        records = await run.evidence.validate(requested)
        if len(records) < len(requested):
            stop = "source_changed"
    evidence = {item.evidence_id: item.statement for item in records}

    def valid(item: Finding) -> bool:
        if allowed and item.item_id not in allowed or not set(item.evidence_ids) <= evidence.keys():
            return False
        if item.calculation_id:
            receipt = run.calculations.get(item.calculation_id)
            return bool(receipt and receipt["value"] == item.value and receipt["unit"] == item.unit
                        and set(receipt["evidence_ids"]) == set(item.evidence_ids))
        if isinstance(item.value, (int, float)):
            text = "\n".join(evidence[identifier].text for identifier in item.evidence_ids)
            return contains_value(text, item.value, item.unit)
        return True

    def checked_finding(item: Finding) -> Finding | None:
        if valid(item):
            return item
        if (item.calculation_id or not isinstance(item.value, (float, int))
                or (allowed and item.item_id not in allowed) or not set(item.evidence_ids) <= evidence.keys()):
            return None
        for identifier in item.evidence_ids:
            corrected = _coefficient_value(item, evidence[identifier].text)
            if corrected is not None:
                return corrected
        # A visual transcription can be cited as such. Machine-usable numeric fields
        # still require the exact value and unit in the original text or table.
        shown = any(ref.model_dump_json() in run.shown_visuals
                    for identifier in item.evidence_ids for ref in evidence[identifier].visuals)
        if shown and contains_value(item.claim, item.value, item.unit):
            return item.model_copy(update={"value": None, "unit": None})
        return None

    findings = tuple(finding for item in draft.items if (finding := checked_finding(item)) is not None)
    conflicts = tuple(
        conflict for conflict in draft.conflicts
        if all(position.item_id == conflict.item_id and valid(position) for position in conflict.positions)
    )
    if not draft_items and not draft.gaps:
        seen = set()
        fallback = []
        for identifier, item in evidence.items():
            item_id = run.supporting_items.get(identifier)
            if item_id is None or item_id in seen or (allowed and item_id not in allowed):
                continue
            if text := item.text.strip()[:220]:
                fallback.append(Finding(item_id=item_id, claim=text, evidence_ids=(identifier,)))
                seen.add(item_id)
        findings = tuple(fallback)
    gaps = {gap.item_id: gap for gap in draft.gaps if not allowed or gap.item_id in allowed}
    covered = {item.item_id for item in findings} | {conflict.item_id for conflict in conflicts}
    missing_ids = (allowed | {item.item_id for item in draft_items}) - covered
    for identifier in sorted(missing_ids):
        gaps.setdefault(identifier, EvidenceGap(
            item_id=identifier,
            reason="source_changed" if stop == "source_changed" else "budget" if run.stop_reason else "insufficient_evidence",
            missing=next((item.question for item in plan if item.item_id == identifier), "缺少可核验的原文证据"),
            checked=tuple(sorted(run.observed_tools.get(identifier, ())))[:8],
        ))
    if not covered and not gaps:
        gaps["task"] = EvidenceGap(item_id="task", reason="insufficient_evidence",
                                  missing="缺少能支撑此次委派的可核验证据。")

    service_failure = stop in {"model_unavailable", "model_contract_error"} or any(
        gap.reason == "service_failure" for gap in gaps.values()
    )
    snapshot = await run.snapshot()

    def citations(items: tuple[Finding, ...], disputed: tuple[EvidenceConflict, ...]) -> tuple[EvidenceCitation, ...]:
        statements = {}
        for finding in (*items, *(point for conflict in disputed for point in conflict.positions)):
            for identifier in finding.evidence_ids:
                statements.setdefault(identifier, []).extend((finding.claim, *finding.conditions, *finding.exceptions))
        return tuple(
            EvidenceCitation(
                evidence_id=identifier, document_id=item.document_id,
                knowledge_base_id=item.knowledge_base_id,
                document_name=item.document_name.root if item.document_name else "知识库原件",
                source_revision_id=item.source_revision_id,
                canonical_revision_id=item.canonical_revision_id,
                chunk_id=item.chunk_id, start=item.start, end=item.end,
                locations=tuple(item.source_locations), locators=tuple(item.locators),
                quote=_citation_quote(item.text, excerpts),
            )
            for identifier, excerpts in statements.items() for item in (evidence[identifier],)
        )

    complete = not gaps and not conflicts and stop == "evidence_complete"
    if not complete and stop == "evidence_complete":
        stop = "investigation_incomplete"
    full = KnowledgeDelivery(
        outcome="complete" if complete else "partial" if covered else "failed" if service_failure else "no_evidence",
        stop_reason=stop, context_id=snapshot.id if covered else None,
        correlation=run.correlation if covered else None, expires_at=snapshot.expires_at if covered else None,
        items=findings, citations=citations(findings, conflicts), conflicts=conflicts, gaps=tuple(gaps.values()),
    )
    if count_tokens_approximately([HumanMessage(content=full.model_input_json())]) <= run.limits.delivery_tokens:
        return full
    retained = full.model_copy(update={"outcome": "partial", "items": (), "conflicts": (), "citations": ()})
    deferred = []
    ids = tuple(dict.fromkeys(item.item_id for item in (*findings, *conflicts)))
    for item_id in sorted(ids, key=lambda identifier: identifier not in blocking):
        items = (*retained.items, *(item for item in findings if item.item_id == item_id))
        disputed = (*retained.conflicts, *(item for item in conflicts if item.item_id == item_id))
        proposed = retained.model_copy(update={"items": items, "conflicts": disputed, "citations": citations(items, disputed)})
        if count_tokens_approximately([HumanMessage(content=proposed.model_input_json())]) <= run.limits.delivery_tokens:
            retained = proposed
        elif run.correlation.run_id and run.correlation.task_tool_call_id and store:
            deferred.append(DeferredItem(
                item_id=item_id, original_run_id=run.correlation.run_id.root,
                original_task_id=run.correlation.task_tool_call_id.root,
                description=next((item.question[:180] for item in plan if item.item_id == item_id), f"已核验事项 {item_id}"),
            ))
        else:
            gaps[item_id] = EvidenceGap(item_id=item_id, reason="budget", missing="结果超出本次交付预算")
    if deferred and run.correlation.thread_id:
        await store.aput(
            ("knowledge-evidence", run.correlation.thread_id.root),
            task_evidence_key(run.correlation.run_id.root, run.correlation.task_tool_call_id.root),
            {"delivery": full.model_dump(mode="json"), "calculations": run.calculations},
        )
    return retained.model_copy(update={"stop_reason": "delivery_budget", "deferred_items": tuple(deferred), "gaps": tuple(gaps.values())})
