"""BILLABLE LIVE TEST: this module creates hosted E2B resources when opted in."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

import pytest
from e2b import (
    AsyncSandbox,
    CommandExitException,
    SandboxNotFoundException,
    SandboxQuery,
    TimeoutException,
)
from httpx import TransportError
from langchain_e2b import AsyncE2BSandbox

from app.workspace_runtime.filesystem.manifest import parse_result_manifest
from app.workspace_runtime.filesystem.sync import (
    MANIFEST_HELPER_COMMAND,
    WorkspaceSynchronizer,
)

RUN_LIVE = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
HAS_KEY = bool(os.getenv("E2B_API_KEY"))
OWNER = "phase3-workspace-live"
WORKDIR = "/workspace"
T = TypeVar("T")
if RUN_LIVE and not HAS_KEY:
    raise pytest.UsageError("E2B live explicitly requested but credential is missing")

pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_KEY),
        reason=(
            "set RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY to create billable "
            "hosted resources"
        ),
    ),
]


async def _listed_owned_sandboxes(run_id: str):
    paginator = AsyncSandbox.list(
        query=SandboxQuery(metadata={"owner": OWNER, "run_id": run_id}),
        limit=100,
    )
    listed = []
    while paginator.has_next:
        listed.extend(await paginator.next_items())
    return listed


async def _retry_transport(operation: Callable[[], Awaitable[T]]) -> T:
    for attempt in range(3):
        try:
            return await operation()
        except (TransportError, TimeoutException):
            if attempt == 2:
                raise
            await asyncio.sleep(2**attempt)
    raise AssertionError("unreachable")


async def _connect_with_retry(sandbox_id: str) -> AsyncSandbox:
    return await _retry_transport(lambda: AsyncSandbox.connect(sandbox_id))


async def _kill_with_retry(sandbox_id: str) -> None:
    await _retry_transport(lambda: AsyncSandbox.kill(sandbox_id))


async def _cleanup_owned_sandboxes(run_id: str, diagnostics: Path) -> None:
    listed = await _listed_owned_sandboxes(run_id)
    diagnostics.write_text(
        json.dumps(
            {
                "owner": OWNER,
                "runId": run_id,
                "sandboxIdsSeenDuringCleanup": [item.sandbox_id for item in listed],
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    for item in listed:
        await _kill_with_retry(item.sandbox_id)
    assert len(await _listed_owned_sandboxes(run_id)) == 0, (
        "phase3-owned hosted resources remain after cleanup"
    )


@pytest.mark.asyncio
async def test_live_offline_workspace_execution_adapter(tmp_path: Path) -> None:
    run_id = str(uuid4())
    diagnostics = tmp_path / "phase3-e2b-owner.json"
    sandbox: AsyncSandbox | None = None
    try:
        sandbox = await AsyncSandbox.create(
            timeout=300,
            secure=True,
            allow_internet_access=False,
            metadata={"owner": OWNER, "run_id": run_id},
            envs={},
        )
        diagnostics.write_text(
            json.dumps(
                {
                    "owner": OWNER,
                    "runId": run_id,
                    "sandboxId": sandbox.sandbox_id,
                },
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        assert await _retry_transport(sandbox.is_running)
        await WorkspaceSynchronizer._clear_workspace(sandbox)
        backend = AsyncE2BSandbox(sandbox=sandbox, workdir=WORKDIR)

        input_bytes = b"41\n"
        initial_mutable = b"before\x00"
        uploaded = await _retry_transport(
            lambda: backend.aupload_files(
                [
                    (f"{WORKDIR}/input.txt", input_bytes),
                    (f"{WORKDIR}/mutable.bin", initial_mutable),
                ]
            )
        )
        assert [item.error for item in uploaded] == [None, None]
        read_back = await _retry_transport(
            lambda: backend.adownload_files([f"{WORKDIR}/input.txt"])
        )
        assert read_back[0].content == input_bytes

        updated_mutable = b"after\x00\xff"
        added_bytes = b"phase-three-added\x00"
        updated = await _retry_transport(
            lambda: backend.aupload_files(
                [
                    (f"{WORKDIR}/mutable.bin", updated_mutable),
                    (f"{WORKDIR}/added.bin", added_bytes),
                ]
            )
        )
        assert [item.error for item in updated] == [None, None]

        executed = await backend.aexecute(
            "set -eu; "
            "value=$(tr -d '\\r\\n ' < /workspace/input.txt); "
            'test "$value" = 41; '
            "printf '42\\n' > /workspace/output.txt; "
            "sha256sum /workspace/output.txt"
        )
        assert executed.exit_code == 0
        expected_output = b"42\n"
        expected_hash = hashlib.sha256(expected_output).hexdigest()
        assert executed.output.split()[0] == expected_hash

        downloaded = await _retry_transport(
            lambda: backend.adownload_files(
                [
                    f"{WORKDIR}/output.txt",
                    f"{WORKDIR}/mutable.bin",
                    f"{WORKDIR}/added.bin",
                ]
            )
        )
        assert [item.content for item in downloaded] == [
            expected_output,
            updated_mutable,
            added_bytes,
        ]
        assert hashlib.sha256(downloaded[0].content).hexdigest() == expected_hash

        manifest_execution = await backend.aexecute(MANIFEST_HELPER_COMMAND)
        assert manifest_execution.exit_code == 0
        manifest = parse_result_manifest(manifest_execution.output.encode("utf-8"))
        assert {
            item.relative_path: (item.size_bytes, item.sha256)
            for item in manifest.entries
        } == {
            "added.bin": (len(added_bytes), hashlib.sha256(added_bytes).hexdigest()),
            "input.txt": (len(input_bytes), hashlib.sha256(input_bytes).hexdigest()),
            "mutable.bin": (
                len(updated_mutable),
                hashlib.sha256(updated_mutable).hexdigest(),
            ),
            "output.txt": (len(expected_output), expected_hash),
        }

        local_work = await backend.aexecute(
            "set -eu; test -f /workspace/output.txt; printf local-ok"
        )
        assert local_work.exit_code == 0
        assert local_work.output == "local-ok"
        with pytest.raises(CommandExitException):
            await _retry_transport(
                lambda: sandbox.commands.run(
                    'python -c "import socket; '
                    "socket.getaddrinfo('example.com', 443)\""
                )
            )
        with pytest.raises(CommandExitException):
            await _retry_transport(
                lambda: sandbox.commands.run(
                    'python -c "import urllib.request; '
                    "urllib.request.urlopen('https://example.com/', timeout=5)\""
                )
            )

        secret_names = [
            "E2B_API_KEY",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "API_SERVER_INTERNAL_TOKEN",
            "POSTGRES_PASSWORD",
            "RFEM_CONTROL_TOKEN",
        ]
        absence = await _retry_transport(
            lambda: sandbox.commands.run(
                'python -c "import os; names='
                + repr(secret_names)
                + '; print(all(name not in os.environ for name in names))"'
            )
        )
        assert absence.stdout.strip() == "True"
        file_scan = await _retry_transport(
            lambda: sandbox.commands.run(
                "set -eu; ! grep -R -E 'E2B_API_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY|"
                "API_SERVER_INTERNAL_TOKEN|POSTGRES_PASSWORD|RFEM_CONTROL_TOKEN' "
                "/workspace"
            )
        )
        assert file_scan.exit_code == 0

        sandbox_id = sandbox.sandbox_id
        connected = await _connect_with_retry(sandbox_id)
        assert connected.sandbox_id == sandbox_id
        assert await _retry_transport(connected.is_running)
        assert (
            bytes(
                await _retry_transport(
                    lambda: connected.files.read(
                        f"{WORKDIR}/output.txt", format="bytes"
                    )
                )
            )
            == expected_output
        )

        await _kill_with_retry(connected.sandbox_id)
        assert not await _retry_transport(sandbox.is_running)
        with pytest.raises(SandboxNotFoundException):
            await _connect_with_retry(sandbox_id)
    finally:
        await _cleanup_owned_sandboxes(run_id, diagnostics)
