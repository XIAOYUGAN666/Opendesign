from __future__ import annotations

from app.agent.workflows.software_common import run_software_workflow


async def software_export_workflow(state: dict) -> dict:
    return await run_software_workflow(
        state,
        action="export",
        requires_approval=True,
    )
