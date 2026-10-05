"""BILLABLE LIVE TEST: verifies isolated offline and online E2B generations."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from e2b import AsyncSandbox, CommandExitException, SandboxNotFoundException, SandboxQuery


RUN_LIVE = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
RUN_ONLINE = os.getenv("RUN_E2B_ONLINE_LIVE_TESTS") == "1"
HAS_KEY = bool(os.getenv("E2B_API_KEY"))
_OWNER = "phase5-online-generation"
_SECRET_NAMES = (
    "E2B_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "API_SERVER_AGENT_TOKEN",
    "POSTGRES_PASSWORD",
)

if RUN_LIVE and RUN_ONLINE and not HAS_KEY:
    raise pytest.UsageError(
        "online E2B live testing was explicitly requested but E2B_API_KEY is missing"
    )

pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.live_e2b_online,
    pytest.mark.skipif(
        not (RUN_LIVE and RUN_ONLINE and HAS_KEY),
        reason=(
            "set RUN_E2B_LIVE_TESTS=1, RUN_E2B_ONLINE_LIVE_TESTS=1 and "
            "E2B_API_KEY to create billable hosted sandboxes"
        ),
    ),
]


async def _owned(metadata: dict[str, str]):
    paginator = AsyncSandbox.list(query=SandboxQuery(metadata=metadata), limit=8)
    result = []
    while paginator.has_next:
        result.extend(await paginator.next_items())
    return result


@pytest.mark.asyncio
async def test_live_online_generation_is_separate_and_eagerly_killed() -> None:
    correlation = str(uuid4())
    metadata = {"runtime-owner": _OWNER, "creation-id": correlation}
    offline: AsyncSandbox | None = None
    online: AsyncSandbox | None = None
    try:
        offline = await AsyncSandbox.create(
            secure=True,
            allow_internet_access=False,
            timeout=300,
            metadata=metadata,
            envs={},
        )
        online = await AsyncSandbox.create(
            secure=True,
            allow_internet_access=True,
            timeout=300,
            metadata=metadata,
            envs={},
        )
        assert await offline.is_running()
        assert await online.is_running()
        assert offline.sandbox_id != online.sandbox_id

        with pytest.raises(CommandExitException):
            await offline.commands.run(
                'python -c "import socket; socket.getaddrinfo(\'example.com\', 443)"'
            )
        connected = await AsyncSandbox.connect(online.sandbox_id)
        assert await connected.is_running()
        outbound = await connected.commands.run(
            'python -c "import urllib.request; urllib.request.urlopen(\'https://example.com/\', timeout=10).read(1)"'
        )
        assert outbound.exit_code == 0
        secret_check = await connected.commands.run(
            "python -c \"import os; names="
            + repr(_SECRET_NAMES)
            + "; print(all(name not in os.environ for name in names))\""
        )
        assert secret_check.stdout.strip() == "True"
        assert len(await _owned(metadata)) == 2

        online_id = online.sandbox_id
        assert await connected.kill()
        assert not await online.is_running()
        with pytest.raises(SandboxNotFoundException):
            await AsyncSandbox.connect(online_id)
    finally:
        for sandbox in (offline, online):
            if sandbox is not None:
                try:
                    if await sandbox.is_running():
                        await sandbox.kill()
                except SandboxNotFoundException:
                    pass
        remaining = await _owned(metadata)
        for item in remaining:
            await AsyncSandbox.kill(item.sandbox_id)
        assert not await _owned(metadata)
