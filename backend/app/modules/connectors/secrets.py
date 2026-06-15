from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import time
from pathlib import Path

from app.modules.connectors.manifest import safe_mcp_name

_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[Path, threading.Lock] = {}


def _safe_segment(value: str, fallback: str) -> str:
    raw = str(value or "").strip()
    slug = safe_mcp_name(raw, fallback)
    if slug == raw:
        return slug
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"{slug}-{digest}"


def _lock_for(path: Path) -> threading.Lock:
    resolved = Path(os.path.normcase(os.path.abspath(path)))
    with _LOCKS_GUARD:
        if resolved not in _PATH_LOCKS:
            _PATH_LOCKS[resolved] = threading.Lock()
        return _PATH_LOCKS[resolved]


def _replace_file(source: Path, target: Path) -> None:
    for attempt in range(5):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.01 * (attempt + 1))


class FileSecretStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path_for(self, connector_id: str, key: str) -> Path:
        root = self.root.resolve()
        path = (
            root
            / _safe_segment(connector_id, "connector")
            / f"{_safe_segment(key, 'secret')}.secret"
        )
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError("secret path must resolve inside the secret root") from exc
        return path

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, object]:
        path = self._path_for(connector_id, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        with _lock_for(path):
            try:
                fd, temp_name = tempfile.mkstemp(
                    dir=path.parent,
                    prefix=f".{path.name}.",
                    suffix=".tmp",
                    text=True,
                )
                temp_path = Path(temp_name)
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(str(value))
                _replace_file(temp_path, path)
                temp_path = None
            finally:
                if temp_path is not None:
                    temp_path.unlink(missing_ok=True)
        return {"configured": True, "key": key, "masked_value": self._mask(str(value))}

    def read_secret(self, connector_id: str, key: str) -> str | None:
        path = self._path_for(connector_id, key)
        with _lock_for(path):
            if not path.exists():
                return None
            return path.read_text(encoding="utf-8")

    def status(self, connector_id: str, key: str) -> dict[str, object]:
        value = self.read_secret(connector_id, key)
        if value is None:
            return {"configured": False, "key": key}
        return {"configured": True, "key": key, "masked_value": self._mask(value)}

    @staticmethod
    def _mask(value: str) -> str:
        if not value:
            return ""
        if len(value) <= 4:
            return "*" * len(value)
        return f"{'*' * max(4, len(value) - 4)}{value[-4:]}"
