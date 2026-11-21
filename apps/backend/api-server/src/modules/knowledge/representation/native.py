"""Project verified native content and cloud evidence into the shared canonical body."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from html import escape
from uuid import UUID, uuid5

from src.modules.knowledge.artifacts.manifest import SourceInventory, SourceObject
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock, TextFormat
from src.modules.knowledge.representation.canonical import canonical_from_normalized
from src.modules.knowledge.representation.formats import NativeItem, NativeSource
from src.modules.knowledge.representation.types import CanonicalBody
from src.modules.knowledge.retrieval.contracts import UnknownLocation

_TEXT_TYPES = frozenset({"text", "title", "paragraph"})


def _text_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _body_text(item: NativeItem) -> tuple[str, TextFormat]:
    if item.kind == "table":
        rows = item.details.get("rows")
        if isinstance(rows, list):
            cells = [
                "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>"
                for row in rows
                if isinstance(row, list)
            ]
            return "<table>" + "".join(cells) + "</table>", TextFormat.HTML
    return item.text, TextFormat.PLAIN


def project_native_source(
    canonical_id: UUID,
    native: NativeSource,
    provider_blocks: tuple[NormalizedBlock, ...],
    *,
    converted_artifact_sha256: str | None = None,
) -> tuple[SourceInventory, tuple[CanonicalBody, ...]]:
    """A unique exact match can ground provider text in a verified native object."""
    items = native.items
    gaps = set(native.gaps)
    converted = converted_artifact_sha256 is not None
    if converted:
        gaps.add("native_locations_in_provider_conversion_only")
    native_keys = Counter(_text_key(item.text) for item in items if item.kind == "text")
    provider_keys = Counter(
        _text_key(block.text)
        for block in provider_blocks
        if block.type in _TEXT_TYPES and block.text
    )
    unique_provider = {
        _text_key(block.text): block
        for block in provider_blocks
        if block.type in _TEXT_TYPES
        and block.text
        and provider_keys[_text_key(block.text)] == 1
        and native_keys[_text_key(block.text)] == 1
        and not (block.parent_block_id or block.aggregate_member_ids or block.asset_refs)
    }
    matched: set[UUID] = set()
    bodies: list[CanonicalBody] = []
    objects: list[SourceObject] = []
    for item in items:
        if len(bodies) >= 80_000:
            gaps.add("native_object_limit")
            break
        location = UnknownLocation(kind="unknown") if converted else item.location
        text, text_format = _body_text(item)
        if len(text) > 1_000_000:
            gaps.add("native_item_text_limit")
            continue
        raw: dict[str, object] = {
            "type": item.kind,
            "native_pointer": item.source_pointer,
            "native_details": item.details,
            "converted_artifact_sha256": converted_artifact_sha256,
        }
        provider_match = unique_provider.get(_text_key(item.text)) if item.kind == "text" else None
        if provider_match is not None:
            matched.add(provider_match.block_id)
            raw["provider_pointer"] = provider_match.source_pointer
            raw["provider_block_sha256"] = provider_match.raw_block_sha256
        digest = hashlib.sha256(
            json.dumps(raw, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
        try:
            block = NormalizedBlock(
                block_id=(
                    provider_match.block_id
                    if provider_match
                    else uuid5(canonical_id, f"native/{item.source_pointer}/{digest}")
                ),
                source_format="derived" if converted else "native",
                source_pointer=item.source_pointer,
                type=(
                    provider_match.type
                    if provider_match
                    else "equation"
                    if item.kind == "formula"
                    else item.kind
                ),
                previous_block_id=provider_match.previous_block_id if provider_match else None,
                next_block_id=provider_match.next_block_id if provider_match else None,
                section_path=provider_match.section_path if provider_match else (),
                reading_order=len(bodies),
                text=text,
                text_format=text_format,
                math_type="spreadsheet_formula" if item.kind == "formula" else None,
                structure=(item.details,) if item.details else (),
                raw_block=raw,
                raw_block_sha256=digest,
            )
        except ValueError:
            gaps.add("native_item_structure_limit")
            if provider_match is not None:
                matched.remove(provider_match.block_id)
            continue
        bodies.append(canonical_from_normalized(block, location=location))
        if not converted:
            objects.append(SourceObject(object_key=item.source_pointer, location=location))
    for block in provider_blocks:
        if block.block_id in matched:
            continue
        if len(bodies) >= 100_000:
            gaps.add("canonical_object_limit")
            break
        gaps.add("provider_output_without_exact_native_location")
        current = block.model_copy(
            update={
                "page_index": None,
                "bbox": None,
                "page_size": None,
                "bbox_coordinate_space": None,
                "reading_order": len(bodies),
            }
        )
        bodies.append(canonical_from_normalized(current, location=UnknownLocation(kind="unknown")))
    if not objects:
        gaps.add("native_inventory_unavailable")
    inventory = SourceInventory(
        objects=tuple(objects),
        status=("verified" if not gaps else "partial" if objects else "unknown"),
        gaps=tuple(sorted(gaps)),
    )
    return inventory, tuple(bodies)


def project_html_source(
    original: NativeSource, provider_blocks: tuple[NormalizedBlock, ...]
) -> tuple[SourceInventory, tuple[CanonicalBody, ...]]:
    """Ground the extracted article using the corresponding uploaded HTML."""
    original_items: dict[str, list[NativeItem]] = {}
    for item in original.items:
        original_items.setdefault(_text_key(item.text), []).append(item)
    provider_keys = Counter(
        _text_key(block.text)
        for block in provider_blocks
        if block.type in _TEXT_TYPES and block.text
    )
    gaps = set(original.gaps)
    objects: list[SourceObject] = []
    bodies: list[CanonicalBody] = []
    for block in provider_blocks:
        key = _text_key(block.text) if block.text and block.type in _TEXT_TYPES else ""
        matches = original_items.get(key, ())
        if len(matches) == 1 and provider_keys[key] == 1:
            match = matches[0]
            location = match.location
            objects.append(SourceObject(object_key=match.source_pointer, location=location))
        else:
            location = UnknownLocation(kind="unknown")
            gaps.add("provider_output_without_exact_native_location")
        bodies.append(canonical_from_normalized(block, location=location))
    return SourceInventory(
        objects=tuple(objects),
        status="verified" if objects and not gaps else "partial" if objects else "unknown",
        gaps=tuple(sorted(gaps)),
    ), tuple(bodies)
