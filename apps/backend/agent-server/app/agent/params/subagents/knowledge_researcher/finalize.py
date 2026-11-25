"""Verify a complete research delivery and project it into bounded evidence packets."""

from __future__ import annotations

import re
import unicodedata
from hashlib import sha256
from difflib import SequenceMatcher

from pydantic import ValidationError
from langchain_core.messages import HumanMessage
from langchain_core.messages.utils import count_tokens_approximately

from app.agent.params.subagents.knowledge_researcher.schemas import (
    DeferredItem,
    DeliveredSourceText,
    EvidenceCitation,
    EvidenceConflict,
    EvidenceDraft,
    EvidenceGap,
    Finding,
    KnowledgeDelivery,
    ResearchItem,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.tools.analysis import contains_value, table_value_rows


def task_evidence_key(run_id, task_id) -> str:
    return f"{run_id}:{task_id}"


def _citation_quote(text, statements, rows: tuple[tuple[int, int], ...] = ()):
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
    start = best_start - max(0, 400 - best_size) // 2
    if rows:
        left, right = min(start for start, _ in rows), max(end for _, end in rows)
        if right - left > 400:
            left, right = rows[0]
        start = min(left, max(start, right - 400))
    start = min(max(0, start), len(text) - 400)
    return text[start:start + 400]


def _finding_table_row(text: str, finding: Finding) -> tuple[int, int] | None:
    if not isinstance(finding.value, (int, float)) or finding.calculation_id:
        return None
    rows = tuple(table_value_rows(text, finding.value, finding.unit))
    if len(rows) < 2:
        return rows[0] if rows else None
    scores = []
    for start, end in rows:
        label = re.sub(r"<[^>]+>", " ", text[start:end])
        scores.append(SequenceMatcher(a=finding.claim, b=label).find_longest_match().size)
    best = max(scores)
    return rows[scores.index(best)] if scores.count(best) == 1 else None


def _citation_locations(item, rows):
    locators = tuple(item.locators)
    if not rows:
        return tuple(item.source_locations), locators
    selected = {}
    for left, right in rows:
        matches = [span.locator for span in item.table_spans
                   if span.start <= left and right <= span.end and span.locator in locators]
        if len(matches) != 1:
            return tuple(item.source_locations), locators
        selected[matches[0].block_id] = matches[0]
    return tuple(locator.location for locator in selected.values()), tuple(selected.values())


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


def _complete_source_text(item: Finding, evidence, unbounded_reads: set[str]) -> str | None:
    by_chunk = {}
    for identifier in item.evidence_ids:
        block = evidence[identifier]
        key = block.canonical_revision_id, block.chunk_id
        by_chunk.setdefault(key, []).append((identifier, block))
    verified_text = []
    for spans in by_chunk.values():
        offset = 0
        reached_end = False
        for identifier, block in sorted(spans, key=lambda span: span[1].start):
            if block.start > offset or not block.text:
                return None
            end_verified = identifier in unbounded_reads and block.next_text_offset is None
            if block.end > offset:
                verified_text.append(block.text[offset - block.start:])
                offset = block.end
                reached_end = end_verified
            elif block.end == offset:
                reached_end |= end_verified
        if not reached_end:
            return None
        verified_text.append("\n\n")
    return "".join(verified_text).removesuffix("\n\n") or None


def required_output_gaps(
    plan: tuple[ResearchItem, ...],
    findings: tuple[Finding, ...],
    conflicts: tuple[EvidenceConflict, ...],
    documented: set[str],
) -> tuple[EvidenceGap, ...]:
    by_item: dict[str, list[Finding]] = {}
    for item in (*findings, *(position for conflict in conflicts for position in conflict.positions)):
        by_item.setdefault(item.item_id, []).append(item)
    missing = []
    for item in plan:
        known = by_item.get(item.item_id, [])
        if item.deliverable == "finding" or (not known and item.item_id in documented):
            continue
        supplied = any(
            (finding.value is not None if item.deliverable == "values" else finding.source_text_id is not None)
            for finding in known
        )
        if not supplied:
            missing.append(EvidenceGap(
                item_id=item.item_id, reason="insufficient_evidence",
                missing=f"尚未交付要求的{'具体数值' if item.deliverable == 'values' else '完整原文'}：{item.question[:900]}",
                next_check="优先从当前事项已经读过的原文补齐；确实缺少时写明具体缺口。",
            ))
    return tuple(missing)


async def verify_delivery(state: dict, run: ResearchRun) -> KnowledgeDelivery:
    try:
        draft = EvidenceDraft.model_validate(state.get("structured_response") or {})
    except ValidationError:
        draft = EvidenceDraft()
    plan = run.plan(state)
    allowed = {item.item_id for item in plan}
    delivery_types = {item.item_id: item.deliverable for item in plan}
    draft_items = (*draft.items, *(position for conflict in draft.conflicts for position in conflict.positions))
    sources = {item.item_id for item in plan if item.deliverable == "source_text"}
    original_reads = tuple(identifier for identifier, items in run.supporting_items.items()
                           if sources.intersection(items) and identifier in run.evidence.unbounded_text_reads)
    cited = tuple(identifier for item in draft_items for identifier in item.evidence_ids)
    requested = tuple(dict.fromkeys((*cited, *original_reads))) if cited else tuple(run.supporting_items)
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
    transcripts: dict[str, DeliveredSourceText] = {}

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
        if isinstance(item.value, str):
            value = " ".join(item.value.split())
            return bool(value) and any(
                value in " ".join(evidence[identifier].text.split()) for identifier in item.evidence_ids
            )
        return True

    def checked_finding(item: Finding) -> Finding | None:
        if item.source_text_id is not None:
            item = item.model_copy(update={"source_text_id": None})
        if delivery_types.get(item.item_id) == "source_text" and valid(item):
            text = _complete_source_text(item, evidence, run.evidence.unbounded_text_reads)
            identifier = sha256(text.encode()).hexdigest() if text else None
            if text and identifier not in transcripts:
                transcripts[identifier] = DeliveredSourceText(id=identifier, text=text)
            return item.model_copy(update={"source_text_id": identifier})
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
    conflicts = []
    for conflict in draft.conflicts:
        positions = tuple(checked_finding(position) for position in conflict.positions if position.item_id == conflict.item_id)
        if len(positions) == len(conflict.positions) and all(position is not None for position in positions):
            conflicts.append(conflict.model_copy(update={"positions": positions}))
    conflicts = tuple(conflicts)
    use_excerpt_fallback = not draft_items and not draft.gaps
    if use_excerpt_fallback or original_reads:
        delivered_sources = {item.item_id for item in findings if item.source_text_id}
        delivered_sources.update(point.item_id for conflict in conflicts for point in conflict.positions if point.source_text_id)
        fallback: dict[str, Finding] = {}
        for identifier, item in evidence.items():
            text = item.text.strip()[:220]
            for item_id in sorted(run.supporting_items.get(identifier, ())):
                if not text or (allowed and item_id not in allowed):
                    continue
                if not use_excerpt_fallback and (item_id not in sources or item_id in delivered_sources):
                    continue
                prior = fallback.get(item_id)
                if prior and (delivery_types.get(item_id) != "source_text" or prior.source_text_id):
                    continue
                finding = checked_finding(Finding(item_id=item_id, claim=text, evidence_ids=(identifier,)))
                if finding and (finding.source_text_id or (use_excerpt_fallback and prior is None)):
                    fallback[item_id] = finding
        findings += tuple(fallback.values())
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
    for gap in required_output_gaps(plan, findings, conflicts, {gap.item_id for gap in draft.gaps}):
        prior = gaps.get(gap.item_id)
        if prior is None:
            gaps[gap.item_id] = gap
        elif gap.missing not in prior.missing:
            gaps[gap.item_id] = prior.model_copy(update={"missing": (gap.missing + "；" + prior.missing)[:1000]})
    if not covered and not gaps:
        gaps["task"] = EvidenceGap(item_id="task", reason="insufficient_evidence",
                                  missing="缺少能支撑此次委派的可核验证据。")

    service_failure = stop in {"model_unavailable", "model_contract_error"} or any(
        gap.reason == "service_failure" for gap in gaps.values()
    )
    snapshot = await run.snapshot()

    by_evidence: dict[str, list[Finding]] = {}
    for finding in (*findings, *(point for conflict in conflicts for point in conflict.positions)):
        for identifier in finding.evidence_ids:
            by_evidence.setdefault(identifier, []).append(finding)
    citations = []
    for identifier, supported in by_evidence.items():
        item = evidence[identifier]
        statements = tuple(text for finding in supported for text in (finding.claim, *finding.conditions, *finding.exceptions))
        rows = tuple(row for finding in supported if (row := _finding_table_row(item.text, finding)) is not None)
        anchors = rows if (
            len(rows) == len(supported) and not any(finding.source_text_id for finding in supported)
        ) else ()
        locations, locators = _citation_locations(item, anchors)
        citations.append(EvidenceCitation(
                evidence_id=identifier, document_id=item.document_id,
                knowledge_base_id=item.knowledge_base_id,
                document_name=item.document_name.root if item.document_name else "知识库原件",
                source_revision_id=item.source_revision_id,
                canonical_revision_id=item.canonical_revision_id,
                chunk_id=item.chunk_id, start=item.start, end=item.end,
                locations=locations, locators=locators,
                quote=_citation_quote(item.text, statements, rows),
        ))

    complete = not gaps and not conflicts and stop == "evidence_complete"
    if not complete and stop == "evidence_complete":
        stop = "investigation_incomplete"
    attached_passages = {item.source_text_id for item in findings}
    attached_passages.update(position.source_text_id for conflict in conflicts for position in conflict.positions)
    return KnowledgeDelivery(
        outcome="complete" if complete else "partial" if covered else "failed" if service_failure else "no_evidence",
        stop_reason=stop, context_id=snapshot.id if covered else None,
        correlation=run.correlation if covered else None, expires_at=snapshot.expires_at if covered else None,
        items=findings, citations=tuple(citations), conflicts=conflicts, gaps=tuple(gaps.values()),
        source_texts=tuple(passage for identifier, passage in transcripts.items() if identifier in attached_passages),
    )


async def finalize_delivery(state: dict, run: ResearchRun, store) -> KnowledgeDelivery:
    full = await verify_delivery(state, run)
    return await project_delivery(full, run, store, blocking={
        item.item_id for item in run.plan(state) if item.priority == "blocking"
    })


async def project_delivery(full: KnowledgeDelivery, run: ResearchRun, store, *, blocking: set[str]) -> KnowledgeDelivery:
    correlation = run.correlation
    reusable = store and correlation.run_id and correlation.task_tool_call_id and correlation.thread_id
    if reusable and (full.items or full.conflicts):
        await store.aput(
            ("knowledge-evidence", correlation.thread_id.root),
            task_evidence_key(correlation.run_id.root, correlation.task_tool_call_id.root),
            {"delivery": full.model_dump(mode="json"), "calculations": run.calculations},
        )
    if count_tokens_approximately([HumanMessage(content=full.model_input_json())]) <= run.limits.delivery_tokens:
        return full
    retained = full.model_copy(update={
        "outcome": "partial", "items": (), "conflicts": (), "citations": (), "source_texts": (),
    })
    deferred = []
    gaps = {gap.item_id: gap for gap in full.gaps}
    findings, conflicts = full.items, full.conflicts
    ids = tuple(dict.fromkeys(item.item_id for item in (*findings, *conflicts)))
    for item_id in sorted(ids, key=lambda identifier: identifier not in blocking):
        items = (*retained.items, *(item for item in findings if item.item_id == item_id))
        disputed = (*retained.conflicts, *(item for item in conflicts if item.item_id == item_id))
        proposed = delivery_selection(retained, full, items, disputed)
        if count_tokens_approximately([HumanMessage(content=proposed.model_input_json())]) <= run.limits.delivery_tokens:
            retained = proposed
        elif reusable:
            deferred.append(DeferredItem(
                item_id=item_id, original_run_id=run.correlation.run_id.root,
                original_task_id=run.correlation.task_tool_call_id.root,
                description=(next((item.claim[:120] for item in findings if item.item_id == item_id), None)
                             or f"已核验事项 {item_id}"),
            ))
        else:
            gaps[item_id] = EvidenceGap(item_id=item_id, reason="budget", missing="结果超出本次交付预算")
    return retained.model_copy(update={"stop_reason": "delivery_budget", "deferred_items": tuple(deferred), "gaps": tuple(gaps.values())})


def delivery_selection(packet: KnowledgeDelivery, full: KnowledgeDelivery, items, conflicts) -> KnowledgeDelivery:
    findings = (*items, *(position for conflict in conflicts for position in conflict.positions))
    cited = {identifier for item in findings for identifier in item.evidence_ids}
    passages = {item.source_text_id for item in findings if item.source_text_id}
    return packet.model_copy(update={
        "items": tuple(items), "conflicts": tuple(conflicts),
        "citations": tuple(citation for citation in full.citations if citation.evidence_id in cited),
        "source_texts": tuple(passage for passage in full.source_texts if passage.id in passages),
    })


def delivery_page(full: KnowledgeDelivery, item_ids: list[str] | None, offset: int) -> KnowledgeDelivery | None:
    wanted = set(item_ids or ())
    sources = {passage.id: passage for passage in full.source_texts}
    expanded = (fragment for item in full.items if not wanted or item.item_id in wanted
                for fragment in _page_finding(item, sources))
    entries = (*expanded, *(item for item in full.conflicts if not wanted or item.item_id in wanted))
    if offset >= len(entries):
        return None
    base = full.model_copy(update={
        "items": (), "conflicts": (), "citations": (), "source_texts": (), "deferred_items": (), "next_offset": None,
        "gaps": tuple(gap for gap in full.gaps if not wanted or gap.item_id in wanted),
    })
    page = base
    full = full.model_copy(update={"source_texts": tuple(sources.values())})
    cursor = offset
    for item in entries[offset:offset + 8]:
        findings, conflicts = page.items, page.conflicts
        if isinstance(item, Finding):
            findings = (*findings, item)
        else:
            conflicts = (*conflicts, item)
        candidate = delivery_selection(base, full, findings, conflicts)
        if cursor > offset and count_tokens_approximately([HumanMessage(content=candidate.model_input_json())]) > LIMITS.delivery_tokens:
            break
        page = candidate
        cursor += 1
    if cursor < len(entries):
        return page.model_copy(update={"next_offset": cursor})
    return page


def _page_finding(item: Finding, sources: dict[str, DeliveredSourceText]):
    # Keep source transcripts readable even when one finding exceeds the delivery window.
    source = sources.get(item.source_text_id) if item.source_text_id else None
    text = source.text if source else item.value
    if not isinstance(text, str) or len(text) <= 6000:
        yield item
        return
    count = (len(text) + 5999) // 6000
    for position in range(count):
        start = position * 6000
        label = f"原文第 {position + 1}/{count} 段"
        fragment = text[start:start + 6000]
        changes = {"claim": f"{item.claim[:900]}（{label}）"}
        if source:
            identifier = sha256(f"{source.id}:{position}".encode()).hexdigest()
            sources.setdefault(identifier, DeliveredSourceText(id=identifier, text=fragment))
            changes["source_text_id"] = identifier
        else:
            changes["value"] = fragment
        yield item.model_copy(update=changes)
