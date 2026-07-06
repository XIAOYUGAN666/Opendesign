from __future__ import annotations

from .index import get_index
from .render import (
    render_enum,
    render_helper,
    render_method,
    render_object,
    render_search,
)


def inspect_rfem_api(query: str) -> str:
    index = get_index()
    if index.error:
        return index.error

    normalized = (query or "").strip()
    if not normalized:
        return (
            "Usage: inspect_rfem_api('LoadCase') | "
            "inspect_rfem_api('ActionCategory office') | "
            "inspect_rfem_api('concrete addon')"
        )

    tokens = normalized.split()
    head = tokens[0]
    head_lower = head.lower()
    filters = [token.lower() for token in tokens[1:]]

    if "." in head and head_lower in index.by_path:
        kind, descriptor = index.by_path[head_lower]
        return (
            render_object([descriptor], filters)
            if kind == "object"
            else render_enum([descriptor], filters)
        )

    if head_lower in index.objects:
        return render_object(index.objects[head_lower], filters)
    if head_lower in index.enums:
        return render_enum(index.enums[head_lower], filters)
    if head_lower in index.methods:
        return render_method(index.methods[head_lower])
    if head_lower in index.helpers:
        return render_helper(index.helpers[head_lower])
    return render_search(index, tokens)
