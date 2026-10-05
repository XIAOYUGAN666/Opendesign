from __future__ import annotations

import os

import pytest
from e2b import AsyncSandbox

from app.workspace_runtime.sandbox.e2b import E2B_TIMEOUT_SECONDS
from app.workspace_runtime.sandbox.template import load_template_identity

ENABLED = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
if ENABLED and not os.getenv("E2B_API_KEY"):
    raise pytest.UsageError("E2B live template gate requires E2B_API_KEY")
pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(
        not ENABLED,
        reason="set RUN_E2B_LIVE_TESTS=1 to create billable hosted sandboxes",
    ),
]


@pytest.mark.asyncio
async def test_pinned_template_creates_distinct_conversation_sandboxes() -> None:
    identity = load_template_identity()
    if identity is None:
        pytest.skip("AGENT_SERVER_TEMPLATE_MANIFEST is required for live E2B")

    sandboxes = []
    try:
        for _ in range(2):
            sandboxes.append(
                await AsyncSandbox.create(
                    template=identity.template_id,
                    secure=True,
                    allow_internet_access=False,
                    timeout=E2B_TIMEOUT_SECONDS,
                )
            )
        first, second = sandboxes
        assert first.sandbox_id != second.sandbox_id
        await first.files.write("/workspace/conversation-private.txt", "private")
        assert await first.files.exists("/workspace/conversation-private.txt")
        assert not await second.files.exists("/workspace/conversation-private.txt")
    finally:
        for sandbox in sandboxes:
            try:
                await sandbox.kill()
            except Exception:
                continue
