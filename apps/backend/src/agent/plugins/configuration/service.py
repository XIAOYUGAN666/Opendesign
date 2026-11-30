"""Single-writer preference service shared by runtime and management."""

from pathlib import Path
from threading import RLock
from types import MappingProxyType

from .model import (
    PreferenceReceipt,
    PreferenceSnapshot,
    PreferenceTarget,
    PreferenceValue,
    validate_preference,
)
from .store import PreferenceStore


class PreferenceService:
    def __init__(self, path: Path):
        self.store = PreferenceStore(path)
        self._snapshot = self.store.read()
        self._lock = RLock()

    def read(self) -> PreferenceSnapshot:
        # A writer publishes one immutable snapshot only after the file is saved.
        return self._snapshot

    def clear_plugin(self, marketplace: str, package_id: str) -> None:
        qualified = f"{package_id}@{marketplace}"
        with self._lock:
            current = self._snapshot
            remaining = {
                target: value
                for target, value in current.values.items()
                if target != ("plugin", marketplace, package_id)
                and not (len(target) > 1 and target[1] == qualified)
            }
            if len(remaining) != len(current.values):
                snapshot = PreferenceSnapshot(current.version + 1, MappingProxyType(remaining))
                self.store.write(snapshot)
                self._snapshot = snapshot

    def save_preference(
        self, target: PreferenceTarget, patch: PreferenceValue | None, expected_version: int
    ) -> PreferenceReceipt:
        validate_preference(target, patch)
        with self._lock:
            current = self._snapshot
            if expected_version != current.version:
                raise ValueError("configurationConflict")
            if target[0] == "subagent":
                package_id, marketplace = target[1].split("@", 1)
                if not current.values.get(("plugin", marketplace, package_id), False):
                    raise ValueError("invalidPreference")
            values = dict(current.values)
            if len(target) == 4 and target[0] == "server" and target[-1] == "approval" and patch is not None:
                tool_prefix = ("tool", target[1], target[2])
                values = {
                    key: value for key, value in values.items()
                    if not (len(key) == 5 and key[:3] == tool_prefix and key[-1] == "approval")
                }
            if patch is None:
                values.pop(target, None)
            else:
                values[target] = patch
            if values == current.values:
                return PreferenceReceipt(current.version, patch)
            next_snapshot = PreferenceSnapshot(current.version + 1, MappingProxyType(values))
            self.store.write(next_snapshot)
            self._snapshot = next_snapshot
            return PreferenceReceipt(next_snapshot.version, patch)
