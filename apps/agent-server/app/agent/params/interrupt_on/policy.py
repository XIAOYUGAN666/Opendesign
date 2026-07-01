from __future__ import annotations

from typing import Any


STATIC_INTERRUPT_ON: dict[str, Any] = {
    "write_file": True,
    "edit_file": True,
}


def create_interrupt_on() -> dict[str, Any]:
    return dict(STATIC_INTERRUPT_ON)
