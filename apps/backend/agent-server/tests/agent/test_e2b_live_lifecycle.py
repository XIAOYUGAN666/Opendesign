from __future__ import annotations

import pytest

from tests.live import test_e2b_sandbox as live_e2b


class FailingCommands:
    def __init__(self) -> None:
        self.command: str | None = None

    async def run(self, command: str) -> None:
        self.command = command
        raise RuntimeError("prepare failed")


class FakeSandbox:
    def __init__(self) -> None:
        self.commands = FailingCommands()
        self.sandbox_id = "phase0-test-sandbox"
        self.kill_called = False

    async def is_running(self) -> bool:
        return not self.kill_called

    async def kill(self) -> bool:
        self.kill_called = True
        return True


@pytest.mark.asyncio
async def test_owned_sandbox_cleans_up_when_workspace_preparation_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sandbox = FakeSandbox()

    async def fake_create(_cls: object, **_kwargs: object) -> FakeSandbox:
        return sandbox

    monkeypatch.setattr(live_e2b.AsyncSandbox, "create", classmethod(fake_create))

    with pytest.raises(RuntimeError, match="prepare failed"):
        async with live_e2b.owned_sandbox(allow_internet_access=False):
            raise AssertionError("the failing preparation must not yield")

    assert sandbox.commands.command == "mkdir -p /home/user/phase0-workspace"
    assert sandbox.kill_called is True
