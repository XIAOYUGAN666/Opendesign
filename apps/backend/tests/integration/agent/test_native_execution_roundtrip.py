from __future__ import annotations

import asyncio
import json
import secrets
import subprocess
import sys
from contextlib import asynccontextmanager
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from src.agent.execution.contracts_generated import (
    Action1,
    Action4,
    CancelExecution,
    ExecutionEvent1,
    ExecutionEvent2,
    ExecutionRequest,
    OpenSession,
    ReadExecution,
    ResolveNetwork,
    StartExecution,
)
from src.agent.execution.runner_client import LocalExecutionError, NativeRunnerClient


@asynccontextmanager
async def runner(root: Path, receipts: Path):
    executable = (
        Path(__file__).resolve().parents[4] / "desktop/src-tauri/target/debug/execution-runner.exe"
    )
    if sys.platform != "win32" or not executable.is_file():
        pytest.skip("requires the local Windows execution-runner Cargo build")
    receipts.mkdir(exist_ok=True)
    child = await asyncio.to_thread(
        subprocess.Popen,
        [str(executable), "--serve"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    assert child.stdin is not None and child.stdout is not None
    token = secrets.token_urlsafe(32)

    def send(message: dict) -> None:
        child.stdin.write(json.dumps(message) + "\n")
        child.stdin.flush()

    async def reply_to_binding() -> None:
        while line := await asyncio.to_thread(child.stdout.readline):
            message = json.loads(line)
            send({"path": str(root) if message["bindingVersion"] == 3 else None})

    responder = None
    try:
        send({"token": token, "receiptDirectory": str(receipts)})
        announcement = await asyncio.wait_for(asyncio.to_thread(child.stdout.readline), 10)
        endpoint = f"http://127.0.0.1:{json.loads(announcement)['port']}/mcp"
        responder = asyncio.create_task(reply_to_binding())
        yield endpoint, token
    finally:
        child.terminate()
        await asyncio.to_thread(child.wait, 10)
        if responder is not None:
            await asyncio.wait_for(responder, 5)


async def terminal(client: NativeRunnerClient, execution_id: str):
    async with asyncio.timeout(10):
        while True:
            update = await client.get_execution(ReadExecution(execution_id=execution_id))
            if update.state in {"succeeded", "failed", "rejected", "cancelled", "unknown"}:
                return update
            await asyncio.sleep(0.02)


@pytest.mark.asyncio
async def test_native_execution_roundtrip_writes_real_file_and_reads_receipt(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    output = root / "result.txt"
    receipts = tmp_path / "state"
    request = OpenSession(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        binding_version=3,
        profile="ask_user",
    )
    execution_id = sha256(b"native roundtrip").hexdigest()
    async with (
        runner(root, receipts) as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        with pytest.raises(LocalExecutionError, match="EXECUTION_REQUEST_REJECTED"):
            await client.open_session(request.model_copy(update={"binding_version": 2}))
        session = await client.open_session(request)
        action = Action4(kind="write", path="result.txt", content="native check")
        prepared = await client.prepare(
            ExecutionRequest(execution_id=execution_id, session=session.handle, action=action)
        )
        assert prepared.decision == "allow"
        assert not output.exists()
        grant = StartExecution(
            execution_id=execution_id,
            approval_id=prepared.approval_id,
            approved=False,
            granted=[],
        )
        await client.execute(grant)
        update = await terminal(client, execution_id)
        assert update.state == "succeeded"
        assert update.exit_code == 0
        assert output.read_text(encoding="utf-8") == "native check"
        assert await client.execute(grant) == update

    async with (
        runner(root, receipts) as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        assert await client.execute(grant) == update
    assert output.read_text(encoding="utf-8") == "native check"


@pytest.mark.asyncio
async def test_native_runner_outside_write_and_live_command_network_approval(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "after-approval.txt"
    request = OpenSession(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        binding_version=3,
        profile="auto_review",
    )
    received = asyncio.Event()

    async def target_server(reader, writer):
        await reader.readuntil(b"\r\n\r\n")
        received.set()
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Length: 12\r\nConnection: close\r\n\r\nlocal-result"
        )
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    # Use a non-loopback interface address so the test goes through the proxy.
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as ip_probe:
        ip_probe.connect(("192.0.2.1", 80))
        host = ip_probe.getsockname()[0]
    listener = await asyncio.start_server(target_server, host, 0)
    port = listener.sockets[0].getsockname()[1]

    async with (
        listener,
        runner(root, tmp_path / "state") as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        session = await client.open_session(request)
        file_id = sha256(b"outside write").hexdigest()
        operation = Action4(kind="write", path=str(target), content="approved")
        prepared = await client.prepare(
            ExecutionRequest(execution_id=file_id, session=session.handle, action=operation)
        )
        assert prepared.decision == "needsApproval"
        with pytest.raises(LocalExecutionError):
            await client.execute(
                StartExecution(
                    execution_id=file_id,
                    approval_id=prepared.approval_id,
                    approved=False,
                    granted=[],
                )
            )
        assert not target.exists()
        await client.execute(
            StartExecution(
                execution_id=file_id,
                approval_id=prepared.approval_id,
                approved=True,
                granted=prepared.scopes,
            )
        )
        result = await terminal(client, file_id)
        detail = await client.get_execution(ReadExecution(execution_id=file_id, after=0))
        assert result.state == "succeeded", getattr(detail.event, "text", None)
        assert target.read_text() == "approved"

        command_id = sha256(b"network after command starts").hexdigest()
        run_command = Action1(
            kind="command", argv=["curl.exe", "--silent", f"http://{host}:{port}/test"]
        )
        prepared = await client.prepare(
            ExecutionRequest(execution_id=command_id, session=session.handle, action=run_command)
        )
        assert prepared.decision == "allow"
        await client.execute(
            StartExecution(
                execution_id=command_id,
                approval_id=prepared.approval_id,
                approved=False,
                granted=[],
            )
        )
        cursor = 0
        output = []
        approved = False
        async with asyncio.timeout(12):
            while True:
                update = await client.get_execution(
                    ReadExecution(execution_id=command_id, after=cursor)
                )
                cursor = update.cursor
                if isinstance(update.event, ExecutionEvent1):
                    assert not received.is_set()
                    assert (update.event.host, update.event.port) == (host, port)
                    await client.resolve_network(
                        ResolveNetwork(
                            execution_id=command_id,
                            request_id=update.event.request_id,
                            allowed=True,
                        )
                    )
                    approved = True
                elif isinstance(update.event, ExecutionEvent2):
                    output.append(update.event.text)
                elif update.state in {"succeeded", "failed", "unknown"}:
                    assert update.state == "succeeded"
                    break
                else:
                    await asyncio.sleep(0.03)
        assert approved and received.is_set() and "".join(output) == "local-result"


@pytest.mark.asyncio
async def test_full_access_uses_the_current_windows_user_without_network_review(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    target = tmp_path / "ordinary-user.txt"
    request = OpenSession(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        binding_version=3,
        profile="full_access",
    )
    async with (
        runner(root, tmp_path / "state") as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        handle = await client.open_session(request)
        execution_id = sha256(b"full-access normal Windows token").hexdigest()
        script = (
            f"Set-Content -LiteralPath '{str(target).replace(chr(39), chr(39) * 2)}' -Value (whoami.exe); "
            "[Console]::OutputEncoding = [Text.Encoding]::UTF8; Write-Output (Get-Location).Path"
        )
        action = Action1(
            kind="command",
            argv=["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        )
        prepared = await client.prepare(
            ExecutionRequest(execution_id=execution_id, session=handle.handle, action=action)
        )
        assert prepared.decision == "allow" and not prepared.scopes
        await client.execute(
            StartExecution(
                execution_id=execution_id,
                approval_id=prepared.approval_id,
                approved=False,
                granted=[],
            )
        )
        assert (await terminal(client, execution_id)).state == "succeeded"
        output = await client.get_execution(ReadExecution(execution_id=execution_id, after=0))
        assert isinstance(output.event, ExecutionEvent2)
        assert output.event.text.strip() == "/workspace"

    reference = await asyncio.to_thread(
        subprocess.check_output, ["whoami.exe"], creationflags=subprocess.CREATE_NO_WINDOW
    )
    assert target.read_bytes().strip() == reference.strip()


async def test_native_command_receives_read_only_attachment_inputs(tmp_path: Path):
    workspace, inputs = tmp_path / "workspace", tmp_path / "inputs"
    workspace.mkdir()
    inputs.mkdir()
    original = inputs / "input.txt"
    original.write_bytes(b"immutable input")
    async with (
        runner(workspace, tmp_path / "state") as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        session = await client.open_session(
            OpenSession(
                thread_id=uuid4(),
                logical_run_id=uuid4(),
                workspace_id=uuid4(),
                binding_version=3,
                profile="ask_user",
            )
        )
        execution_id = sha256(b"read-only command input").hexdigest()
        script = (
            "$ErrorActionPreference='Stop'; $inputPath = Join-Path $env:ATTACHMENTS_DIR 'input.txt'; "
            "[IO.File]::Copy($inputPath, 'copied.txt'); "
            "try { [IO.File]::WriteAllText($inputPath, 'unexpected') } catch { exit 0 }; exit 1"
        )
        prepared = await client.prepare(
            ExecutionRequest(
                execution_id=execution_id,
                session=session.handle,
                input_directory=str(inputs),
                action=Action1(
                    kind="command", argv=["powershell.exe", "-NoProfile", "-Command", script]
                ),
            )
        )
        assert prepared.decision == "allow"
        await client.execute(
            StartExecution(
                execution_id=execution_id,
                approval_id=prepared.approval_id,
                approved=False,
                granted=[],
            )
        )
        assert (await terminal(client, execution_id)).state == "succeeded"
    assert (workspace / "copied.txt").read_bytes() == original.read_bytes() == b"immutable input"


@pytest.mark.parametrize("profile", ["ask_user", "full_access"])
async def test_native_cancellation_stops_the_command_process_tree(tmp_path: Path, profile):
    root = tmp_path / "workspace"
    root.mkdir()
    started = root / "child.txt"
    async with (
        runner(root, tmp_path / "state") as (endpoint, token),
        NativeRunnerClient.connect(endpoint, token) as client,
    ):
        session = await client.open_session(
            OpenSession(
                thread_id=uuid4(),
                logical_run_id=uuid4(),
                workspace_id=uuid4(),
                binding_version=3,
                profile=profile,
            )
        )
        execution_id = sha256(b"cancel a command and its child").hexdigest()
        script = (
            "$ErrorActionPreference='Stop'; "
            "$child = Start-Process -FilePath 'powershell.exe' -ArgumentList "
            "'-NoProfile -NonInteractive -Command Start-Sleep -Seconds 30' -PassThru -NoNewWindow; "
            "Set-Content -LiteralPath child.txt -Value $child.Id; $child.WaitForExit()"
        )
        prepared = await client.prepare(
            ExecutionRequest(
                execution_id=execution_id,
                session=session.handle,
                action=Action1(
                    kind="command", argv=["powershell.exe", "-NoProfile", "-Command", script]
                ),
            )
        )
        assert prepared.decision == "allow"
        await client.execute(
            StartExecution(
                execution_id=execution_id,
                approval_id=prepared.approval_id,
                approved=False,
                granted=[],
            )
        )
        async with asyncio.timeout(10):
            while not started.exists():
                await asyncio.sleep(0.03)
        await client.cancel(CancelExecution(execution_id=execution_id))
        assert (await terminal(client, execution_id)).state == "cancelled"
        child_pid = int(started.read_text())
        probe = await asyncio.to_thread(
            subprocess.run,
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"if (Get-Process -Id {child_pid} -ErrorAction SilentlyContinue) {{ exit 1 }}",
            ],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        assert probe.returncode == 0


async def test_full_access_obeys_the_current_user_windows_acl(tmp_path: Path):
    if sys.platform != "win32":
        pytest.skip("requires Windows filesystem ACLs")
    workspace = tmp_path / "workspace"
    protected = tmp_path / "protected"
    workspace.mkdir()
    protected.mkdir()
    target = protected / "denied.txt"
    current_sid = await asyncio.to_thread(
        subprocess.check_output,
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "[Security.Principal.WindowsIdentity]::GetCurrent().User.Value",
        ],
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    sid = current_sid.strip()
    await asyncio.to_thread(
        subprocess.run,
        ["icacls.exe", str(protected), "/deny", f"*{sid}:(W)"],
        check=True,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        async with (
            runner(workspace, tmp_path / "state") as (endpoint, token),
            NativeRunnerClient.connect(endpoint, token) as client,
        ):
            session = await client.open_session(
                OpenSession(
                    thread_id=uuid4(),
                    logical_run_id=uuid4(),
                    workspace_id=uuid4(),
                    binding_version=3,
                    profile="full_access",
                )
            )
            execution_id = sha256(b"current Windows ACL denies write").hexdigest()
            quoted = str(target).replace("'", "''")
            script = f"$ErrorActionPreference='Stop'; [IO.File]::WriteAllText('{quoted}', 'must be denied')"
            prepared = await client.prepare(
                ExecutionRequest(
                    execution_id=execution_id,
                    session=session.handle,
                    action=Action1(
                        kind="command", argv=["powershell.exe", "-NoProfile", "-Command", script]
                    ),
                )
            )
            assert prepared.decision == "allow"
            await client.execute(
                StartExecution(
                    execution_id=execution_id,
                    approval_id=prepared.approval_id,
                    approved=False,
                    granted=[],
                )
            )
            assert (await terminal(client, execution_id)).state == "failed"
            assert not target.exists()
    finally:
        await asyncio.to_thread(
            subprocess.run,
            ["icacls.exe", str(protected), "/remove:d", f"*{sid}"],
            check=True,
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
