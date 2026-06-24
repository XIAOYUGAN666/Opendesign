from __future__ import annotations

from app.agent.workflows.software_common import run_software_workflow


async def software_write_workflow(state: dict) -> dict:
    return await run_software_workflow(
        state,
        action="create",
        requires_approval=True,
    )
