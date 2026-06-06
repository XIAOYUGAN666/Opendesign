from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    id: str
    display_name: str
    vendor: str
    module: str
    default_host: str
    default_port: int
    default_transport: str
    default_key_name: str
    default_enable_script_tool: bool
    default_python: Path
    requirements_path: Path
    secret_config_path_factory: Callable[[], Path]
    timeout_seconds: int = 60

    def mcp_url(self, config: ConnectorUserConfig) -> str:
        return f"http://{config.host}:{config.port}/mcp"

    def secret_config_path(self) -> Path:
        return self.secret_config_path_factory()

    def install_command(self) -> str:
        return (
            f"{self.default_python} -m pip install -r "
            f"{self.requirements_path}"
        )


@dataclass(frozen=True, slots=True)
class ConnectorUserConfig:
    id: str
    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    python: str = ""
    key_name: str = "default"
    enable_script_tool: bool = False

    @classmethod
    def from_manifest(
        cls,
        manifest: ConnectorManifest,
        raw: dict[str, object] | None = None,
    ) -> ConnectorUserConfig:
        data = raw or {}
        return cls(
            id=manifest.id,
            enabled=bool(data.get("enabled", False)),
            host=str(data.get("host") or manifest.default_host),
            port=int(data.get("port") or manifest.default_port),
            python=str(data.get("python") or manifest.default_python),
            key_name=str(data.get("key_name") or manifest.default_key_name),
            enable_script_tool=bool(
                data.get(
                    "enable_script_tool",
                    manifest.default_enable_script_tool,
                )
            ),
        )

    def to_json(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "host": self.host,
            "port": self.port,
            "python": self.python,
            "key_name": self.key_name,
            "enable_script_tool": self.enable_script_tool,
        }

