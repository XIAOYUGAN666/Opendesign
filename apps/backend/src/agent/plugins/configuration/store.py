"""Atomic TOML preference storage."""

import json
import os
import tempfile
import tomllib
from pathlib import Path
from types import MappingProxyType

from .model import PreferenceSnapshot, validate_preference


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as temp:
        temporary = Path(temp.name)
        try:
            temp.write(text)
            temp.flush()
            os.fsync(temp.fileno())
        except BaseException:
            temp.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class PreferenceStore:
    def __init__(self, path: Path):
        self.path = path

    def read(self) -> PreferenceSnapshot:
        try:
            content = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return PreferenceSnapshot(0, MappingProxyType({}))
        doc = tomllib.loads(content)
        version = doc["version"]
        if type(version) is not int or version < 0:
            raise ValueError("invalidConfiguration")
        values = {}
        for row in doc.get("preferences", []):
            target = tuple(row["target"])
            value = row["value"]
            # The retired "approve" mode used the same policy as "auto".
            if value == "approve":
                value = "auto"
            validate_preference(target, value)
            if target in values:
                raise ValueError("invalidConfiguration")
            values[target] = value
        return PreferenceSnapshot(version, MappingProxyType(values))

    def write(self, snapshot: PreferenceSnapshot) -> None:
        lines = [f"version = {snapshot.version}"]
        for target, value in sorted(snapshot.values.items()):
            lines.extend((
                "",
                "[[preferences]]",
                f"target = {json.dumps(target, ensure_ascii=False)}",
                f"value = {json.dumps(value, ensure_ascii=False)}",
            ))
        atomic_write(self.path, "\n".join(lines) + "\n")
