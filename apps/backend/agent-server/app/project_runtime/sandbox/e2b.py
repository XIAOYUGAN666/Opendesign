from __future__ import annotations

from e2b import AsyncSandbox
from langchain_e2b import AsyncE2BSandbox

WORKSPACE_ROOT = "/workspace"
E2B_TIMEOUT_SECONDS = 1800


def create_execution_backend(sandbox: AsyncSandbox) -> AsyncE2BSandbox:
    """Wrap an exact provider instance in the supported Deep Agents backend."""

    return AsyncE2BSandbox(
        sandbox=sandbox,
        workdir=WORKSPACE_ROOT,
        timeout=E2B_TIMEOUT_SECONDS,
    )
