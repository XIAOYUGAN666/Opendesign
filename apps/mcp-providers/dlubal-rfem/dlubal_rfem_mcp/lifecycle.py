from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import SERVER_VERSION
from .script_runner import ExecutionGate
from .session import RfemSession
from .settings import DEFAULT_RFEM_EXE_PATH, Settings, find_dlubal_exe


class HealthStatus(BaseModel):
    """Read-only health details that never contain a path or credential."""

    model_config = ConfigDict(populate_by_name=True)

    server_version: str = Field(default=SERVER_VERSION, alias="serverVersion")
    configured: bool
    rfem_installed: bool = Field(alias="rfemInstalled")
    rfem_process_running: bool = Field(alias="rfemProcessRunning")
    api_status: Literal["connected", "disconnected", "busy", "unconfigured"] = Field(
        alias="apiStatus"
    )
    execution_status: Literal["idle", "busy", "faulted"] = Field(
        alias="executionStatus"
    )
    declared_tools: list[str] = Field(alias="declaredTools")
    visible_tools: list[str] = Field(alias="visibleTools")


class ProviderHealthProbe:
    """Collect provider diagnostics without changing RFEM process state."""

    def __init__(
        self,
        *,
        gate: ExecutionGate,
        settings_loader: Callable[[], Settings],
        installation_checker: Callable[[], bool],
        process_checker: Callable[[], bool],
        connection_checker: Callable[[Settings], bool],
    ) -> None:
        self.gate = gate
        self.settings_loader = settings_loader
        self.installation_checker = installation_checker
        self.process_checker = process_checker
        self.connection_checker = connection_checker

    def snapshot(
        self,
        *,
        declared_tools: Iterable[str],
        visible_tools: Iterable[str],
    ) -> HealthStatus:
        try:
            settings = self.settings_loader()
            configured = True
        except Exception:
            settings = None
            configured = False

        try:
            installed = bool(self.installation_checker())
        except Exception:
            installed = False
        try:
            running = bool(self.process_checker())
        except Exception:
            running = False

        execution_status = self.gate.status
        if execution_status == "busy":
            api_status: Literal["connected", "disconnected", "busy", "unconfigured"] = "busy"
        elif not configured:
            api_status = "unconfigured"
        elif execution_status == "faulted":
            api_status = "disconnected"
        else:
            try:
                connected = running and bool(self.connection_checker(settings))
            except Exception:
                connected = False
            api_status = "connected" if connected else "disconnected"

        return HealthStatus(
            configured=configured,
            rfemInstalled=installed,
            rfemProcessRunning=running,
            apiStatus=api_status,
            executionStatus=execution_status,
            declaredTools=list(declared_tools),
            visibleTools=list(visible_tools),
        )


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


def rfem_is_installed() -> bool:
    """Report installation presence only; never return the discovered path."""
    configured = os.environ.get("DLUBAL_RFEM_EXE_PATH")
    if configured and Path(configured).is_file():
        return True
    if DEFAULT_RFEM_EXE_PATH.is_file():
        return True
    return find_dlubal_exe("RFEM 6", "RFEM6.exe", "RFEM6") is not None


def settings_connection_checker(settings: Settings) -> bool:
    session = RfemSession(
        settings.api_key_name,
        settings.required_api_key,
        settings.api_url,
        settings.api_port,
    )
    return session.is_connected()


def build_health_probe(gate: ExecutionGate) -> ProviderHealthProbe:
    """Build the provider-local health probe from official RFEM settings."""
    return ProviderHealthProbe(
        gate=gate,
        settings_loader=Settings.load,
        installation_checker=rfem_is_installed,
        process_checker=is_rfem_running,
        connection_checker=settings_connection_checker,
    )
