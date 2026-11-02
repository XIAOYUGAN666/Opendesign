"""Application categories for the qualified Content List V2 top-level contract.

This mapping does not classify middle-json children or inline spans independently.
Producer qualification and normalization own those relationships.
"""

from __future__ import annotations

from src.modules.knowledge.enums import PointKind

_CONTENT_LIST_V2: dict[str, PointKind] = {
    "paragraph": PointKind.TEXT_CHUNK,
    "title": PointKind.TEXT_CHUNK,
    "list": PointKind.TEXT_CHUNK,
    "index": PointKind.TEXT_CHUNK,
    "image": PointKind.IMAGE,
    "seal": PointKind.IMAGE,
    "chart": PointKind.CHART,
    "table": PointKind.TABLE,
    "equation_interline": PointKind.FORMULA,
    "code": PointKind.CODE,
    "algorithm": PointKind.CODE,
    "page_header": PointKind.AUXILIARY,
    "page_footer": PointKind.AUXILIARY,
    "page_number": PointKind.AUXILIARY,
    "page_aside_text": PointKind.AUXILIARY,
    "page_footnote": PointKind.AUXILIARY,
}

_NORMALIZED_TYPES = {
    **_CONTENT_LIST_V2,
    "text": PointKind.TEXT_CHUNK,
    "equation": PointKind.FORMULA,
    "formula": PointKind.FORMULA,
    "header": PointKind.AUXILIARY,
    "footer": PointKind.AUXILIARY,
    "aside": PointKind.AUXILIARY,
    "caption": PointKind.AUXILIARY,
    "footnote": PointKind.AUXILIARY,
    "reference": PointKind.AUXILIARY,
}


def classify_content(
    content_type: str, *, output_format: str, subtype: str | None = None
) -> PointKind:
    """Classify an already validated top-level V2 item, without a fallback class."""
    if output_format not in {"content_list_v2", "normalized"}:
        raise ValueError("classification requires a qualified output format")
    try:
        mapping = _CONTENT_LIST_V2 if output_format == "content_list_v2" else _NORMALIZED_TYPES
        return mapping[content_type]
    except KeyError:
        raise ValueError("content item is outside the qualified top-level contract") from None
