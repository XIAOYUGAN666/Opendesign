from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from e2b import AsyncSandbox, CommandExitException
from langchain_e2b import AsyncE2BSandbox


RUN_LIVE = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
HAS_KEY = bool(os.getenv("E2B_API_KEY"))
WORKDIR = "/home/user/phase0-workspace"
if RUN_LIVE and not HAS_KEY:
    raise pytest.UsageError("E2B live explicitly requested but credential is missing")

pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_KEY),
        reason="set RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY to create hosted E2B resources",
    ),
]


async def create_owned_sandbox(
    *, allow_internet_access: bool, run_id: str, slot: str
) -> AsyncSandbox:
    return await AsyncSandbox.create(
        timeout=300,
        secure=True,
        allow_internet_access=allow_internet_access,
        metadata={
            "owner": "phase0-compatibility",
            "run_id": run_id,
            "slot": slot,
        },
        envs={},
    )


async def kill_owned_sandboxes(sandboxes: list[AsyncSandbox]) -> None:
    async with asyncio.timeout(30):
        results = await asyncio.gather(
            *(asyncio.shield(sandbox.kill()) for sandbox in sandboxes),
            return_exceptions=True,
        )
    failures = [result for result in results if isinstance(result, BaseException)]
    if failures:
        raise failures[0]
    assert not any(await asyncio.gather(*(sandbox.is_running() for sandbox in sandboxes)))


@asynccontextmanager
async def owned_sandbox(*, allow_internet_access: bool):
    sandbox = await create_owned_sandbox(
        allow_internet_access=allow_internet_access,
        run_id=str(uuid4()),
        slot="single",
    )
    try:
        await sandbox.commands.run(f"mkdir -p {WORKDIR}")
        assert await sandbox.is_running(), f"sandbox {sandbox.sandbox_id} is not running"
        yield sandbox
    finally:
        await kill_owned_sandboxes([sandbox])


@pytest.mark.asyncio
async def test_live_two_concurrent_sandboxes_accept_selected_timeout() -> None:
    run_id = str(uuid4())
    slots = ("concurrent-a", "concurrent-b")
    results = await asyncio.gather(
        *(
            create_owned_sandbox(
                allow_internet_access=False,
                run_id=run_id,
                slot=slot,
            )
            for slot in slots
        ),
        return_exceptions=True,
    )
    sandboxes = [result for result in results if isinstance(result, AsyncSandbox)]

    try:
        failures = [result for result in results if isinstance(result, BaseException)]
        if failures:
            raise failures[0]

        assert len(sandboxes) == 2
        assert len({sandbox.sandbox_id for sandbox in sandboxes}) == 2
        assert all(await asyncio.gather(*(sandbox.is_running() for sandbox in sandboxes)))

        infos = await asyncio.gather(*(sandbox.get_info() for sandbox in sandboxes))
        for info, slot in zip(infos, slots, strict=True):
            assert info.allow_internet_access is False
            assert info.metadata == {
                "owner": "phase0-compatibility",
                "run_id": run_id,
                "slot": slot,
            }
            assert info.end_at - info.started_at >= timedelta(seconds=295)
    finally:
        await kill_owned_sandboxes(sandboxes)


@pytest.mark.asyncio
async def test_live_lifecycle_connect_and_binary_file_plane() -> None:
    first = b"\x00\xffOpenDesign\r\n"
    second = b"phase-zero\x00fixture"
    async with owned_sandbox(allow_internet_access=False) as sandbox:
        backend = AsyncE2BSandbox(sandbox=sandbox, workdir=WORKDIR)
        uploaded = await backend.aupload_files(
            [(f"{WORKDIR}/first.bin", first), (f"{WORKDIR}/second.bin", second)]
        )
        assert [item.error for item in uploaded] == [None, None]
        downloaded = await backend.adownload_files(
            [f"{WORKDIR}/first.bin", f"{WORKDIR}/second.bin"]
        )
        assert [item.content for item in downloaded] == [first, second]
        executed = await backend.aexecute(
            f"python -c \"from pathlib import Path; assert Path('{WORKDIR}/first.bin').exists()\""
        )
        assert executed.exit_code == 0
        sandbox_id = sandbox.sandbox_id
        connected = await AsyncSandbox.connect(sandbox_id)
        assert await connected.is_running(), f"sandbox {sandbox_id} did not reconnect"
        assert bytes(await connected.files.read(f"{WORKDIR}/first.bin", format="bytes")) == first
        membership = await connected.commands.run(
            "python -c \"import os; print(all(name not in os.environ for name in "
            "['E2B_API_KEY','OPENAI_API_KEY','ANTHROPIC_API_KEY','HOST_ONLY_SENTINEL']))\""
        )
        assert membership.stdout.strip() == "True"


@pytest.mark.asyncio
async def test_live_network_mode_uses_new_generation_after_kill() -> None:
    first_id: str
    async with owned_sandbox(allow_internet_access=False) as offline:
        first_id = offline.sandbox_id
        await offline.files.write(f"{WORKDIR}/generation-one", b"one")
        with pytest.raises(CommandExitException):
            await offline.commands.run(
                "python -c \"import urllib.request; urllib.request.urlopen('https://example.com/', timeout=5)\""
            )

    async with owned_sandbox(allow_internet_access=True) as online:
        assert online.sandbox_id != first_id
        result = await online.commands.run(
            "python -c \"import urllib.request; print(urllib.request.urlopen('https://example.com/', timeout=10).status)\""
        )
        assert result.stdout.strip() == "200"
        with pytest.raises(Exception):
            await online.files.read(f"{WORKDIR}/generation-one", format="bytes")


@pytest.mark.live_e2b_network_update
@pytest.mark.skipif(
    os.getenv("RUN_E2B_NETWORK_UPDATE_TESTS") != "1",
    reason="set RUN_E2B_NETWORK_UPDATE_TESTS=1 for the diagnostic dynamic-network probe",
)
@pytest.mark.asyncio
async def test_live_dynamic_network_update_is_diagnostic_only() -> None:
    async with owned_sandbox(allow_internet_access=True) as sandbox:
        before = await sandbox.commands.run(
            "python -c \"import urllib.request; print(urllib.request.urlopen('https://example.com/', timeout=10).status)\""
        )
        assert before.stdout.strip() == "200"
        sandbox_id = sandbox.sandbox_id
        await sandbox.update_network({"allow_internet_access": False})
        with pytest.raises(CommandExitException):
            await sandbox.commands.run(
                "python -c \"import urllib.request; urllib.request.urlopen('https://example.com/', timeout=5)\""
            )
        assert sandbox.sandbox_id == sandbox_id


@pytest.mark.live_e2b_beta_pause
@pytest.mark.skipif(
    os.getenv("RUN_E2B_BETA_PAUSE_TESTS") != "1",
    reason="set RUN_E2B_BETA_PAUSE_TESTS=1 for optional beta pause evidence",
)
@pytest.mark.asyncio
async def test_live_beta_pause_is_optional() -> None:
    async with owned_sandbox(allow_internet_access=False) as sandbox:
        await sandbox.files.write(f"{WORKDIR}/pause-fixture", b"phase-zero")
        try:
            await sandbox.beta_pause()
        except Exception as error:
            if os.getenv("REQUIRE_E2B_BETA_PAUSE") == "1":
                raise
            pytest.skip(f"E2B beta pause unavailable: {type(error).__name__}")
        reconnected = await AsyncSandbox.connect(sandbox.sandbox_id)
        assert bytes(
            await reconnected.files.read(f"{WORKDIR}/pause-fixture", format="bytes")
        ) == b"phase-zero"
