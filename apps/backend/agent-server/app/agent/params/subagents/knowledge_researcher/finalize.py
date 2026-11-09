"""Finalize a bounded evidence packet from verified research state."""

from __future__ import annotations

from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    EvidenceLocator,
    EvidenceValidity,
    PageLocation,
    SafeSearchCorrelation,
    VisualEvidenceReference,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    EvidenceQuote,
    KnowledgeCatalogPage,
    KnowledgeContext,
    KnowledgeDraft,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchState


def locator_key(locator: EvidenceLocator) -> tuple:
    return (
        locator.canonical_revision_id, locator.block_id,
        locator.location.model_dump_json(by_alias=True, exclude_none=True),
    )


def unavailable_context(*gaps: str) -> KnowledgeContext:
    return KnowledgeContext(
        kind="knowledge_context",
        status="unavailable", answer="当前研究未取得足以交付的可核验证据。",
        gaps=tuple(dict.fromkeys(gaps or ("evidence_unavailable",)))[:16],
    )


def finalize_context(state: ResearchState, validity: EvidenceValidity) -> KnowledgeContext:
    gaps = list(state.get("gaps", ()))
    if state.get("stop_reason"):
        return unavailable_context(*gaps, state["stop_reason"])
    if validity.status != "valid" or validity.context_id is None or validity.expires_at is None:
        return unavailable_context(*gaps)
    try:
        draft = KnowledgeDraft.model_validate(state["structured_response"])
        observed = {
            locator_key(EvidenceLocator.model_validate(item)) for item in state.get("read_set", ())
        }
        correlation = SafeSearchCorrelation.model_validate(state["correlation"])
        snippets: dict[tuple, list[str]] = {}
        for item in state.get("source_text", ()):
            excerpt = EvidenceQuote.model_validate(item)
            snippets.setdefault(locator_key(excerpt.locator), []).append(excerpt.text)
    except (KeyError, ValidationError):
        return unavailable_context("evidence_contract_unavailable")
    citations = {locator_key(item): item for item in draft.citations}
    if draft.catalog_only and not citations and not draft.quotes:
        try:
            pages = tuple(KnowledgeCatalogPage.model_validate(item) for item in state.get("catalog_pages", ()))
        except ValidationError:
            return unavailable_context("catalog_unavailable")
        if not pages or any(page.result.status == "unavailable" for page in pages):
            return unavailable_context("catalog_unavailable")
        if any(page.result.coverage != "verified" or not page.result.exhausted for page in pages):
            gaps.append("catalog_coverage_incomplete")
        return KnowledgeContext(
            kind="knowledge_context", status="partial" if gaps else "verified",
            answer="本轮已核对授权范围内的知识库目录。请依据所附目录记录和覆盖范围作答。",
            context_id=validity.context_id, correlation=correlation, expires_at=validity.expires_at,
            catalog=pages, gaps=tuple(dict.fromkeys(gaps))[:16],
        )
    if not citations or citations.keys() - observed:
        return unavailable_context("citation_not_verified")
    verified_quotes = tuple(
        quote for quote in draft.quotes
        if locator_key(quote.locator) in citations
        and any(quote.text in text for text in snippets.get(locator_key(quote.locator), ()))
    )
    answer = draft.answer
    if len(verified_quotes) != len(draft.quotes):
        gaps.append("quote_not_verified")
        if any(quote.text in answer for quote in draft.quotes if quote not in verified_quotes):
            answer = "已定位可核验的来源。请依据原文和可用图像复核，无法确认的逐字引文已省略。"
            verified_quotes = tuple(
                EvidenceQuote(locator=locator, text=snippets[key][0])
                for key, locator in citations.items() if key in snippets
            )[:4]
    delivered = tuple(citations.values())[:12]
    pending = tuple(citations.values())[12:]
    if pending:
        gaps.append("citation_budget_exhausted")
    delivered_keys = {locator_key(locator) for locator in delivered}
    visuals = []
    pending_visuals = []
    visual_bytes = 0
    seen = set()
    candidates = []
    for item in state.get("visual_references", ()):
        try:
            visual = VisualEvidenceReference.model_validate(item)
        except ValidationError:
            gaps.append("visual_reference_unavailable")
            continue
        scope = tuple(locator.location for locator in delivered if locator.canonical_revision_id == visual.canonical_revision_id)
        exact = visual.location in scope
        same_page = isinstance(visual.location, PageLocation) and any(
            isinstance(location, PageLocation)
            and location.physical_page == visual.location.physical_page
            and (location.region is None or visual.location.region is None)
            for location in scope
        )
        if exact or same_page:
            candidates.append((exact, visual))
    for _, visual in sorted(candidates, key=lambda candidate: candidate[0], reverse=True):
        if visual.representation_id in seen:
            continue
        seen.add(visual.representation_id)
        if (
            len(visuals) >= LIMITS.max_visual_count or visual.size_bytes > LIMITS.max_visual_bytes_each
            or visual_bytes + visual.size_bytes > LIMITS.max_visual_bytes_total
        ):
            pending_visuals.append(visual)
        else:
            visuals.append(visual)
            visual_bytes += visual.size_bytes
    if pending_visuals:
        gaps.append("visual_budget_exhausted")
    gaps.extend(draft.gaps)
    return KnowledgeContext(
        kind="knowledge_context",
        status="partial" if gaps else "verified",
        answer=answer,
        context_id=validity.context_id, correlation=correlation, expires_at=validity.expires_at,
        requirements=draft.requirements, citations=delivered,
        quotes=tuple(quote for quote in verified_quotes if locator_key(quote.locator) in delivered_keys),
        visuals=tuple(visuals), pending_citations=pending, pending_visuals=tuple(pending_visuals[:12]),
        gaps=tuple(dict.fromkeys(gaps))[:16],
    )
