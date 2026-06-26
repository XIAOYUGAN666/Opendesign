from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.agent.workflows.software_common import run_software_workflow


async def software_execute_workflow(
    state: dict,
    *,
    interrupt_func: Callable[[dict[str, Any]], Any] | None = None,
) -> dict:
    return await run_software_workflow(
        state,
        action="execute",
        requires_approval=True,
        interrupt_func=interrupt_func,
    )
