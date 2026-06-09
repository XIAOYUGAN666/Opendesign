from __future__ import annotations

import hashlib
import os
from pathlib import Path

from app.mcp_runtime.manifest import safe_mcp_name


def _safe_segment(value: str, fallback: str) -> str:
    raw = str(value or "").strip()
    slug = safe_mcp_name(raw, fallback)
    if slug == raw:
        return slug
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"{slug}-{digest}"


class FileSecretStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path_for(self, connector_id: str, key: str) -> Path:
        root = self.root.resolve()
        path = (
            root
            / _safe_segment(connector_id, "connector")
            / f"{_safe_segment(key, 'secret')}.secret"
        ).resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError("secret path must resolve inside the secret root") from exc
        return path

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, object]:
        path = self._path_for(connector_id, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_name(f".{path.name}.tmp")
        temp_path.write_text(str(value), encoding="utf-8")
        os.replace(temp_path, path)
        return {"configured": True, "key": key, "masked_value": self._mask(str(value))}

    def read_secret(self, connector_id: str, key: str) -> str | None:
        path = self._path_for(connector_id, key)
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
