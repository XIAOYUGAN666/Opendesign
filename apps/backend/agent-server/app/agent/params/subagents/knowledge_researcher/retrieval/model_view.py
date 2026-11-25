"""Project navigation and evidence onto the investigation model request."""

from __future__ import annotations

import json

from langchain_core.messages import ToolMessage

from .models import location_labels

_ORIGINAL_READS = frozenset({"read_evidence", "read_visual"})
_OUTLINES = frozenset({"navigate_structure", "list_document_outline"})
_CHUNK_SEARCHES = frozenset({"search_hybrid", "search_lexical", "search_semantic", "search_visual", "locate_evidence"})
_PROJECTED_TOOLS = _ORIGINAL_READS | _OUTLINES | _CHUNK_SEARCHES
_NAVIGATION_ADDRESS = (
    "document_id", "canonical_revision_id", "source_revision_id", "chunk_id", "start", "end",
)


def _original(chunk, seen):
    identifier = chunk.get("evidence_id")
    if not identifier:
        return chunk
    if identifier in seen:
        return {"evidence_id": identifier}
    seen.add(identifier)
    view = {key: value for key, value in chunk.items()
            if key not in {"locators", "visualTargets", "visuals", "sourceLocations"}}
    return view | {"sourceLocations": location_labels(chunk.get("sourceLocations", []))}


def _outline_record(record):
    view = {key: record[key] for key in ("id", "parent_id", "ordinal", "role", "title", "category")
            if record.get(key) is not None}
    if synopsis := record.get("text"):
        view["excerpt"] = synopsis[:400]
    sources = record.get("sources") or []
    anchors = {}
    pages = set()
    for source in sources:
        addresses = source.get("locations") or []
        pages.update(location["physicalPage"] for location in addresses if location.get("physicalPage"))
        key = source.get("canonical_revision_id"), source.get("chunk_id")
        if key not in anchors and len(anchors) < 3:
            anchors[key] = {field: source[field] for field in _NAVIGATION_ADDRESS if source.get(field) is not None}
            anchors[key]["locations"] = location_labels(addresses)[:4]
    if anchors:
        view.update(sources=list(anchors.values()), source_count=len(sources))
    if pages:
        view["physical_pages"] = {"first": min(pages), "last": max(pages)}
    return view


def _search_payload(payload, seen):
    for group in payload if isinstance(payload, list) else (payload,):
        if not isinstance(group, dict) or not isinstance(hits := group.get("hits"), list):
            continue
        for index, hit in enumerate(hits):
            view = {key: value for key, value in hit.items()
                    if key not in {"library_rank", "source_locations", "excerpt"}}
            excerpt = hit.get("excerpt", "")[:450]
            key = hit.get("canonical_revision_id"), hit.get("chunk_id"), excerpt
            if key in seen:
                hits[index] = {"chunk_id": key[1], "score": hit.get("score")}
                continue
            if all(key):
                seen.add(key)
            view["source_locations"] = location_labels(hit.get("source_locations", []))[:6]
            view["excerpt"] = excerpt
            hits[index] = view


def investigation_messages(messages):
    """Keep full tool results in LangGraph while sending each read only once."""
    originals = set()
    candidates = set()
    for message in messages:
        if (not isinstance(message, ToolMessage) or not isinstance(message.content, str)
                or message.name not in _PROJECTED_TOOLS):
            yield message
            continue
        try:
            payload = json.loads(message.content)
        except ValueError:
            yield message
            continue
        if message.name in _CHUNK_SEARCHES:
            _search_payload(payload, candidates)
        elif isinstance(payload, dict) and isinstance(items := payload.get("items"), list):
            if message.name in _ORIGINAL_READS:
                for item in items:
                    if "primary" in item:
                        item.pop("original_media", None)
                        item["primary"] = _original(item["primary"], originals)
                        item["neighbors"] = [_original(chunk, originals) for chunk in item.get("neighbors", ())]
            else:
                for index, item in enumerate(items):
                    items[index] = item | {"record": _outline_record(item["record"])} if "record" in item else _outline_record(item)
        yield message.model_copy(update={"content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))})
