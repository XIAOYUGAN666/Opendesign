from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from app.modules.connectors.manifest import safe_mcp_name

LogStream = Literal["server", "runtime"]
_STREAMS = {"server", "runtime"}
_MAX_BYTES = 10 * 1024 * 1024


def _safe_segment(value: str, fallback: str = "connector") -> str:
    return safe_mcp_name(str(value or "").strip(), fallback)


class ConnectorLogStore:
    def __init__(self, root: str | Path, max_bytes: int = _MAX_BYTES) -> None:
        self.root = Path(root)
        self.max_bytes = max_bytes

    def _path_for(self, connector_id: str, stream: str) -> Path:
        if stream not in _STREAMS:
            raise ValueError("stream must be server or runtime")
        root = self.root.resolve()
        path = (root / _safe_segment(connector_id) / f"{stream}.log").resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError("log path must resolve inside the log root") from exc
        return path

    def log_path(self, connector_id: str, stream: LogStream) -> Path:
        return self._path_for(connector_id, stream)

    def append(self, connector_id: str, stream: LogStream, line: str) -> None:
        path = self._path_for(connector_id, stream)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._rotate_if_needed(path)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{str(line).rstrip(chr(10)).rstrip(chr(13))}\n")

    def tail(self, connector_id: str, lines: int = 100) -> dict[str, object]:
        limit = max(0, int(lines))
        return {
            "connector_id": connector_id,
            "server_log": self._tail_file(self._path_for(connector_id, "server"), limit),
            "runtime_log": self._tail_file(self._path_for(connector_id, "runtime"), limit),
        }

    def _rotate_if_needed(self, path: Path) -> None:
        if not path.exists() or path.stat().st_size <= self.max_bytes:
            return
        rotated = path.with_suffix(f"{path.suffix}.1")
        if rotated.exists():
            rotated.unlink()
        os.replace(path, rotated)

    @staticmethod
    def _tail_file(path: Path, lines: int) -> list[str]:
        if lines <= 0 or not path.exists():
            return []
        return path.read_text(encoding="utf-8").splitlines()[-lines:]
