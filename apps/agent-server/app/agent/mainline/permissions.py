from __future__ import annotations

from typing import Any


SIDE_EFFECT_TOOL_PREFIXES = (
    "dlubal_rfem_create_",
    "dlubal_rfem_update_",
    "dlubal_rfem_delete_",
    "dlubal_rfem_run_",
    "dlubal_rfem_close_",
    "write_",
    "edit_",
)

DESTRUCTIVE_TOOL_PREFIXES = (
    "dlubal_rfem_delete_",
    "dlubal_rfem_close_",
)


def create_interrupt_on(tool_names: list[str]) -> dict[str, Any]:
    interrupt_on: dict[str, Any] = {}
    for name in tool_names:
        if name in {"write_file", "edit_file"}:
            interrupt_on[name] = True
            continue
        if any(name.startswith(prefix) for prefix in DESTRUCTIVE_TOOL_PREFIXES):
            interrupt_on[name] = {"allowed_decisions": ["approve", "reject"]}
            continue
        if any(name.startswith(prefix) for prefix in SIDE_EFFECT_TOOL_PREFIXES):
            interrupt_on[name] = {"allowed_decisions": ["approve", "edit", "reject"]}
    return interrupt_on
