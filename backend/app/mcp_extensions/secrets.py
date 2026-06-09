from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from app.mcp_extensions.manifest import safe_mcp_name

_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[Path, threading.Lock] = {}


def _lock_for(path: Path) -> threading.Lock:
    resolved = path.resolve()
    with _LOCKS_GUARD:
        if resolved not in _PATH_LOCKS:
            _PATH_LOCKS[resolved] = threading.Lock()
        return _PATH_LOCKS[resolved]


class FileSecretStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path_for(self, connector_id: str) -> Path:
        raw = str(connector_id or "").strip()
        if raw != safe_mcp_name(raw, "connector"):
            raise ValueError("connector_id must be a safe connector identifier")
        root = self.root.resolve()
        path = (root / f"{raw}.json").resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError("connector_id must resolve inside the secret root") from exc
        return path

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, object]:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self._path_for(connector_id)
        with _lock_for(path):
            data: dict[str, object] = {}
            if path.exists():
                parsed = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(parsed, dict):
                    data = parsed
            data[str(key)] = str(value)
            temp_path = path.with_name(f".{path.name}.tmp")
            temp_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temp_path, path)
        return {"connector_id": connector_id, "key": key, "configured": True}

    def status(self, connector_id: str, key: str) -> dict[str, object]:
        path = self._path_for(connector_id)
        configured = False
        with _lock_for(path):
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                configured = isinstance(data, dict) and bool(data.get(key))
        return {"connector_id": connector_id, "key": key, "configured": configured}
