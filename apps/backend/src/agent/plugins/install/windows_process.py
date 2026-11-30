"""Explicit one-time credential handle inheritance for Windows setup."""

import msvcrt
import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from time import monotonic, sleep
from uuid import uuid4

from .setup import SetupCancelled, _windows_child_path

_INHERIT_LOCK = Lock()


@contextmanager
def secret_pipe() -> Iterator[tuple[int, int, subprocess.STARTUPINFO]]:
    reader, writer = os.pipe()
    try:
        handle = msvcrt.get_osfhandle(reader)
        startup = subprocess.STARTUPINFO()
        startup.lpAttributeList = {"handle_list": [handle]}
        with _INHERIT_LOCK:
            os.set_handle_inheritable(handle, True)
            try:
                yield handle, writer, startup
            finally:
                os.set_handle_inheritable(handle, False)
    finally:
        os.close(reader)
        os.close(writer)


def run_elevated(executable, cwd, payload: bytes, timeout: float, args=(), data_directory=None, cancel=None) -> tuple[bytes, int]:
    """Run the already verified administrator entry with a PID-bound local pipe."""
    import pywintypes
    import win32api
    import win32event
    import win32file
    import win32pipe
    import win32process
    import win32security
    from win32com.shell import shell, shellcon

    name = rf"\\.\pipe\plugin-setup-{uuid4().hex}"
    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
        "D:P(A;;GA;;;OW)(A;;GA;;;BA)(A;;GA;;;SY)", win32security.SDDL_REVISION_1
    )
    pipe = win32pipe.CreateNamedPipe(
        name, win32pipe.PIPE_ACCESS_DUPLEX | 0x00080000,
        win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE | win32pipe.PIPE_NOWAIT | 8,
        1, 65536, 65536, 0, attributes,
    )
    process = None
    try:
        try:
            parameters = [*args, "--setup-pipe", name]
            if data_directory is not None:
                parameters.extend(("--data-directory", _windows_child_path(data_directory.resolve(strict=True))))
            process = shell.ShellExecuteEx(
                fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,
                lpVerb="runas", lpFile=_windows_child_path(executable), lpDirectory=_windows_child_path(cwd),
                lpParameters=subprocess.list2cmdline(parameters), nShow=0,
            )["hProcess"]
        except pywintypes.error as error:
            if error.winerror == 1223:
                raise ValueError("elevationCancelled") from error
            raise ValueError("elevationUnavailable") from error
        deadline = monotonic() + timeout
        while True:
            if cancel is not None and cancel.is_set():
                raise SetupCancelled()
            try:
                win32pipe.ConnectNamedPipe(pipe)
                break
            except pywintypes.error as error:
                if error.winerror == 535:
                    break
                if error.winerror != 536 or monotonic() >= deadline:
                    raise ValueError("setupPipeUnavailable") from error
                sleep(0.02)
        if win32pipe.GetNamedPipeClientProcessId(pipe) != win32process.GetProcessId(process):
            raise ValueError("invalidSetupPeer")
        win32file.WriteFile(pipe, payload)
        output = bytearray()
        exited = False
        while True:
            if cancel is not None and cancel.is_set():
                raise SetupCancelled()
            if monotonic() >= deadline:
                raise ValueError("setupTimeout")
            try:
                _, available, _ = win32pipe.PeekNamedPipe(pipe, 0)
                if available:
                    _, chunk = win32file.ReadFile(pipe, min(available, 65536))
                    output.extend(chunk)
                    if len(output) > 4 * 1024 * 1024:
                        raise ValueError("invalidSetupMessage")
                    continue
            except pywintypes.error as error:
                if error.winerror not in (109, 232, 233):
                    raise
            if exited:
                return bytes(output), win32process.GetExitCodeProcess(process)
            exited = win32event.WaitForSingleObject(process, 20) == win32event.WAIT_OBJECT_0
    finally:
        pipe.Close()
        if process is not None:
            if win32event.WaitForSingleObject(process, 0) != win32event.WAIT_OBJECT_0:
                try:
                    win32api.TerminateProcess(process, 1)
                except pywintypes.error:
                    pass
            process.Close()
