from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO


@dataclass(slots=True)
class _ManagedProcess:
    process: subprocess.Popen
    stdout: TextIO
    stderr: TextIO | None = None

    def close_handles(self) -> None:
        self.stdout.close()
        if self.stderr is not None and self.stderr is not self.stdout:
            self.stderr.close()


class LocalProcessManager:
    def __init__(self) -> None:
        self._processes: dict[str, _ManagedProcess] = {}

    def status(self, connector_id: str) -> dict[str, Any]:
        managed = self._processes.get(connector_id)
        if managed is None:
            return {"running": False, "pid": None}
        if managed.process.poll() is None:
            return {"running": True, "pid": managed.process.pid}
        managed.close_handles()
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}

    def start(
        self,
        connector_id: str,
        command: list[str],
        *,
        cwd: str | Path,
        env: dict[str, str],
        stdout_path: str | Path,
        stderr_path: str | Path,
    ) -> dict[str, Any]:
        existing = self.status(connector_id)
        if existing["running"]:
            return existing
        stdout_file = Path(stdout_path)
        stderr_file = Path(stderr_path)
        stdout_file.parent.mkdir(parents=True, exist_ok=True)
        stderr_file.parent.mkdir(parents=True, exist_ok=True)
        stdout = stdout_file.open("a", encoding="utf-8")
        stderr = stdout if stderr_file == stdout_file else stderr_file.open("a", encoding="utf-8")
        try:
            process = subprocess.Popen(
                command,
                cwd=str(cwd),
                env=env,
                stdout=stdout,
                stderr=stderr,
                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
        except Exception:
            stdout.close()
            if stderr is not stdout:
                stderr.close()
            raise
        self._processes[connector_id] = _ManagedProcess(process, stdout, stderr)
        return {"running": True, "pid": process.pid}

    def stop(self, connector_id: str) -> dict[str, Any]:
        managed = self._processes.get(connector_id)
        if managed is None:
            return {"running": False, "pid": None}
        process = managed.process
        if process.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
            else:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        managed.close_handles()
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}
