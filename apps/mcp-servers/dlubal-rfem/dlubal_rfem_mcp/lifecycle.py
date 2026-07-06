from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from .session import RfemSession
from .settings import Settings


def is_rfem_running() -> bool:
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq RFEM6.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return "RFEM6.exe" in result.stdout


def launch_rfem(executable: Path) -> None:
    creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([str(executable)], creationflags=creation_flags)


def start_rfem(
    settings: Settings,
    session: RfemSession,
    *,
    process_checker: Callable[[], bool] = is_rfem_running,
    process_launcher: Callable[[Path], Any] = launch_rfem,
    sleep: Callable[[float], Any] = time.sleep,
    attempts: int = 22,
    interval_seconds: float = 2,
) -> dict[str, Any]:
    if session_is_connected(session):
        return {"status": "running", "started": False, "apiConnected": True}

    process_was_running = process_checker()
    if not process_was_running:
        if not settings.rfem_exe_path.is_file():
            raise FileNotFoundError(
                "RFEM executable not found; set DLUBAL_RFEM_EXE_PATH to RFEM6.exe"
            )
        process_launcher(settings.rfem_exe_path)

    for attempt in range(attempts):
        try:
            probe_connection(session)
        except Exception:
            if attempt + 1 < attempts:
                sleep(interval_seconds)
            continue
        return {
            "status": "running",
            "started": not process_was_running,
            "apiConnected": True,
        }

    raise TimeoutError("RFEM process is running but its API did not become reachable")


def health_check(
    session: RfemSession,
    *,
    server_version: str,
    available_tools: Iterable[str],
    process_checker: Callable[[], bool] = is_rfem_running,
) -> dict[str, Any]:
    return {
        "serverVersion": server_version,
        "rfemProcessRunning": process_checker(),
        "rfemApiConnected": session_is_connected(session),
        "availableTools": list(available_tools),
    }


def session_is_connected(session: Any) -> bool:
    connected = getattr(session, "is_connected", False)
    return bool(connected() if callable(connected) else connected)


def probe_connection(session: Any) -> None:
    if hasattr(session, "connection"):
        with session.connection():
            return
    session.get_active_app()
