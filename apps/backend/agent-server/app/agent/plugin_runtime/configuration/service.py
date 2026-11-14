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
            if current.values.get(target) == patch:
                return PreferenceReceipt(current.version, patch)
            values = dict(current.values)
            if patch is None:
                values.pop(target)
            else:
                values[target] = patch
            next_snapshot = PreferenceSnapshot(current.version + 1, MappingProxyType(values))
            self.store.write(next_snapshot)
            self._snapshot = next_snapshot
            return PreferenceReceipt(next_snapshot.version, patch)
