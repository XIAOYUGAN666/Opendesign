from __future__ import annotations

from .index import access_path, field_type, relation_of

_MAX_FIELDS = 40
_MAX_ENUM = 40
_ENUM_LIST_NOFILTER = 15
_MAX_SEARCH = 25


def render_object(descriptors, filters: list[str]) -> str:
    ordered = sorted(descriptors, key=lambda item: access_path(item.full_name).casefold())
    descriptor = ordered[0]
    path = access_path(descriptor.full_name)
    fields = list(descriptor.fields)
    if filters:
        fields = [field for field in fields if any(term in field.name.lower() for term in filters)]
        if not fields:
            return (
                f"{descriptor.name} ({path}): no field matches {filters}. "
                f"Run inspect_rfem_api('{descriptor.name}') to list all fields."
            )

    shown = fields[:_MAX_FIELDS]
    lines = [f"{descriptor.name}  ({path})"]
    for field in shown:
        line = f"  {field.name}: {field_type(field)}"
        relation = relation_of(field)
        if relation:
            line += f"  (ref -> {relation})"
        if field.enum_type is not None:
            line += f"   # inspect_rfem_api('{access_path(field.enum_type.full_name)} <term>')"
        lines.append(line)
    if len(fields) > len(shown):
        lines.append(
            f"  ... (+{len(fields) - len(shown)} more fields; add a term to filter, "
            f"e.g. inspect_rfem_api('{descriptor.name} <term>'))"
        )
    if len(ordered) > 1:
        others = ", ".join(access_path(item.full_name) for item in ordered[1:])
        lines.append(f"(name also matches: {others})")
    return "\n".join(lines)


def render_enum(enums, filters: list[str]) -> str:
    ordered = sorted(enums, key=lambda item: access_path(item.full_name).casefold())
    enum = ordered[0]
    path = access_path(enum.full_name)
    values = [value.name for value in enum.values]
    total = len(values)

    if filters:
        matches = [value for value in values if all(term in value.lower() for term in filters)]
        if not matches:
            return (
                f"{enum.name}: no value matches {filters} (of {total}). "
                f"Try another term. Path: {path}"
            )
        body = matches[:_MAX_ENUM]
        lines = [
            f"{enum.name} ({path}) - {len(matches)} match(es) for {filters} "
            f"(of {total} values):"
        ]
        lines += [f"  {value}" for value in body]
        lines.append(f"Usage: <obj>.<field> = {path}.{body[0]}")
        if len(matches) > len(body):
            lines.append(f"  ... (+{len(matches) - len(body)} more; refine the term)")
    else:
        head = min(_ENUM_LIST_NOFILTER, total)
        lines = [
            f"{enum.name} ({path}) - {total} values. Add a term to filter, e.g. "
            f"inspect_rfem_api('{enum.name} office'). First {head}:"
        ]
        lines += [f"  {value}" for value in values[:head]]

    if len(ordered) > 1:
        others = ", ".join(access_path(item.full_name) for item in ordered[1:])
        lines.append(f"(name also matches: {others})")
    return "\n".join(lines)


def render_method(method: tuple[str, str, str]) -> str:
    name, signature, summary = method
    lines = [f"app.{name}{signature}"]
    if summary:
        lines.append(f"  {summary}")
    return "\n".join(lines)


def render_helper(helper: tuple[str, str, str]) -> str:
    name, signature, summary = helper
    lines = [f"{name}{signature}"]
    if summary:
        lines.append(f"  {summary}")
    return "\n".join(lines)


def render_search(index, tokens: list[str]) -> str:
    terms = [token.lower() for token in tokens]
    kind_rank = {
        "helper": 4,
        "method": 3,
        "object": 3,
        "field": 2,
        "enum": 2,
        "enum_value": 1,
    }
    scored = []
    for haystack, display, kind, drilldown in index.search:
        score = sum(1 for term in terms if term in haystack)
        if score:
            scored.append((score, kind_rank.get(kind, 0), display, kind, drilldown))

    if not scored:
        return (
            f"No RFEM API match for {tokens}. Try a class name (e.g. 'LoadCase'), "
            "an enum (e.g. 'ActionCategory office'), or a keyword "
            "(e.g. 'concrete addon')."
        )

    scored.sort(
        key=lambda item: (
            -item[0],
            -item[1],
            item[2].casefold(),
            item[3],
            item[4].casefold(),
        )
    )
    lines = [f"Matches for {tokens}:"]
    for _, _, display, kind, drilldown in scored[:_MAX_SEARCH]:
        if kind in {"field", "object", "method", "helper"}:
            hint = f"   -> inspect_rfem_api('{drilldown}')"
        elif kind == "enum_value":
            hint = f"   (enum {drilldown})"
        else:
            hint = ""
        lines.append(f"  [{kind}] {display}{hint}")
    if len(scored) > _MAX_SEARCH:
        lines.append(f"  ... (+{len(scored) - _MAX_SEARCH} more; refine your query)")
    return "\n".join(lines)
