"""Own test descendants before allowing a Windows process to execute."""

from __future__ import annotations

import ctypes
import subprocess
import time
from collections.abc import Mapping
from ctypes import wintypes
from pathlib import Path


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("ProcessTime", ctypes.c_int64),
        ("JobTime", ctypes.c_int64),
        ("Flags", wintypes.DWORD),
        ("MinimumWorkingSet", ctypes.c_size_t),
        ("MaximumWorkingSet", ctypes.c_size_t),
        ("ActiveProcesses", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("Priority", wintypes.DWORD),
        ("Scheduling", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("Basic", _BasicLimits),
        ("IoCounters", ctypes.c_uint64 * 6),
        ("ProcessMemory", ctypes.c_size_t),
        ("JobMemory", ctypes.c_size_t),
        ("PeakProcessMemory", ctypes.c_size_t),
        ("PeakJobMemory", ctypes.c_size_t),
    ]


class _Accounting(ctypes.Structure):
    _fields_ = [
        ("UserTime", ctypes.c_int64),
        ("KernelTime", ctypes.c_int64),
        ("PeriodUserTime", ctypes.c_int64),
        ("PeriodKernelTime", ctypes.c_int64),
        ("PageFaults", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TerminatedProcesses", wintypes.DWORD),
    ]


def wait_process(process: int, timeout: float):
    import _winapi

    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Test-owned command timed out after {timeout}s.")
        # Short waits return control to Python so KeyboardInterrupt remains responsive.
        if (
            _winapi.WaitForSingleObject(process, min(50, max(1, int(remaining * 1000))))
            != _winapi.WAIT_TIMEOUT
        ):
            return


def run_in_job(
    args: list[str], *, cwd: Path, env: Mapping[str, str], timeout: float
) -> int:
    import _winapi

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": ([ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
        "SetInformationJobObject": (
            [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD],
            wintypes.BOOL,
        ),
        "AssignProcessToJobObject": ([wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
        "ResumeThread": ([wintypes.HANDLE], wintypes.DWORD),
        "TerminateJobObject": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        "QueryInformationJobObject": (
            [
                wintypes.HANDLE,
                ctypes.c_int,
                ctypes.c_void_p,
                wintypes.DWORD,
                ctypes.c_void_p,
            ],
            wintypes.BOOL,
        ),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
    }
    for name, (arguments, result) in signatures.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = arguments, result
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    process = thread = None
    assigned = False
    try:
        limits = _ExtendedLimits()
        limits.Basic.Flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(
            job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        # Retain the primary thread handle: no interpreter/user code runs before assignment.
        process, thread, _, _ = _winapi.CreateProcess(
            None,
            subprocess.list2cmdline(args),
            None,
            None,
            False,
            0x4 | subprocess.CREATE_NEW_PROCESS_GROUP,
            dict(env),
            str(cwd),
            subprocess.STARTUPINFO(),
        )
        if not kernel.AssignProcessToJobObject(job, process):
            raise ctypes.WinError(ctypes.get_last_error())
        assigned = True
        if kernel.ResumeThread(thread) == 0xFFFFFFFF:
            raise ctypes.WinError(ctypes.get_last_error())
        wait_process(process, timeout)
        return _winapi.GetExitCodeProcess(process)
    finally:
        try:
            if process is not None:
                if assigned:
                    if not kernel.TerminateJobObject(job, 1):
                        raise ctypes.WinError(ctypes.get_last_error())
                    deadline = time.monotonic() + 5
                    while True:
                        accounting = _Accounting()
                        if not kernel.QueryInformationJobObject(
                            job,
                            1,
                            ctypes.byref(accounting),
                            ctypes.sizeof(accounting),
                            None,
                        ):
                            raise ctypes.WinError(ctypes.get_last_error())
                        if accounting.ActiveProcesses == 0:
                            break
                        if time.monotonic() >= deadline:
                            raise TimeoutError("Test-owned process job did not stop.")
                        time.sleep(0.01)
                else:
                    _winapi.TerminateProcess(process, 1)
        finally:
            if thread is not None:
                _winapi.CloseHandle(thread)
            if process is not None:
                _winapi.CloseHandle(process)
            kernel.CloseHandle(job)
