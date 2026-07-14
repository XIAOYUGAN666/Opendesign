from __future__ import annotations

from .index import get_index
from .render import (
    render_enum,
    render_helper,
    render_method,
    render_object,
    render_search,
)


MAX_OUTPUT_CHARACTERS = 32_768
TRUNCATION_NOTICE = "\n[Output truncated; refine the query to drill down.]"


def apply_output_budget(value: str) -> str:
    """Limit every introspection response, including a single large line."""
    if len(value) <= MAX_OUTPUT_CHARACTERS:
        return value
    keep = MAX_OUTPUT_CHARACTERS - len(TRUNCATION_NOTICE)
    return value[:keep] + TRUNCATION_NOTICE


def inspect_rfem_api(query: str) -> str:
    index = get_index()
    if index.error:
        raise RuntimeError("RFEM API introspection is unavailable")

    normalized = (query or "").strip()
    if not normalized:
        result = (
            "Usage: inspect_rfem_api('LoadCase') | "
            "inspect_rfem_api('ActionCategory office') | "
            "inspect_rfem_api('concrete addon')"
        )
    else:
        tokens = normalized.split()
        head = tokens[0]
        head_lower = head.lower()
        filters = [token.lower() for token in tokens[1:]]

        if "." in head and head_lower in index.by_path:
            kind, descriptor = index.by_path[head_lower]
            result = (
                render_object([descriptor], filters)
                if kind == "object"
                else render_enum([descriptor], filters)
            )
        elif head_lower in index.objects:
            result = render_object(index.objects[head_lower], filters)
        elif head_lower in index.enums:
            result = render_enum(index.enums[head_lower], filters)
        elif head_lower in index.methods:
            result = render_method(index.methods[head_lower])
        elif head_lower in index.helpers:
            result = render_helper(index.helpers[head_lower])
        else:
            result = render_search(index, tokens)
    return apply_output_budget(result)
