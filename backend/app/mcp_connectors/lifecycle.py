from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from app.mcp_connectors.models import ConnectorManifest, ConnectorUserConfig


class ConnectorProcessManager:
    def __init__(self) -> None:
        self._processes: dict[str, subprocess.Popen] = {}

    def status(self, connector_id: str) -> dict[str, Any]:
        process = self._processes.get(connector_id)
        if process is None:
            return {"running": False, "pid": None}
        if process.poll() is None:
            return {"running": True, "pid": process.pid}
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}

    def start(
        self,
        manifest: ConnectorManifest,
        config: ConnectorUserConfig,
    ) -> dict[str, Any]:
        existing = self.status(manifest.id)
        if existing["running"]:
            return existing

        python_path = Path(config.python)
        if not python_path.exists():
            return {
                "running": False,
                "pid": None,
                "error": f"Python runtime not found: {python_path}",
            }

        command = self.build_command(manifest, config)
        process = subprocess.Popen(
            command,
            cwd=str(Path(__file__).resolve().parents[2]),
            env=self.build_env(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        self._processes[manifest.id] = process
        return {"running": True, "pid": process.pid}

    def stop(self, connector_id: str) -> dict[str, Any]:
        process = self._processes.get(connector_id)
        if process is None or process.poll() is not None:
            self._processes.pop(connector_id, None)
            return {"running": False, "pid": None}

        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}

    def restart(
        self,
        manifest: ConnectorManifest,
        config: ConnectorUserConfig,
    ) -> dict[str, Any]:
        self.stop(manifest.id)
        return self.start(manifest, config)

    def build_command(
        self,
        manifest: ConnectorManifest,
        config: ConnectorUserConfig,
    ) -> list[str]:
        command = [
            config.python,
            "-m",
            manifest.module,
            "--host",
            config.host,
            "--port",
            str(config.port),
            "--transport",
            manifest.default_transport,
            "--key-name",
            config.key_name,
        ]
        if config.enable_script_tool:
            command.append("--enable-script-tool")
        return command

    def build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        backend_root = str(Path(__file__).resolve().parents[2])
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = (
            f"{backend_root}{os.pathsep}{existing}" if existing else backend_root
        )
        return env


PROCESS_MANAGER = ConnectorProcessManager()

