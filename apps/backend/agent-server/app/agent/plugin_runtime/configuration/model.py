"""Persisted plugin preference targets and configuration receipts."""

from collections.abc import Mapping
from dataclasses import dataclass

PreferenceTarget = tuple[str, ...]
PreferenceValue = str | bool
APPROVAL_MODES = frozenset({"auto", "prompt", "writes", "approve"})


@dataclass(frozen=True, slots=True)
class PreferenceSnapshot:
    version: int
    values: Mapping[PreferenceTarget, PreferenceValue]


@dataclass(frozen=True, slots=True)
class PreferenceReceipt:
    version: int
    value: PreferenceValue | None


def validate_preference(target: PreferenceTarget, value: PreferenceValue | None) -> None:
    if not target or not all(isinstance(part, str) and part for part in target):
        raise ValueError("invalidPreference")
    kind = target[0]
    approval = kind in {"server", "tool"} and target[-1] == "approval"
    expected = {"plugin": {2, 3}, "skill": {3}, "server": {3}, "tool": {4}}.get(kind, set())
    length = len(target) - int(approval)
    if length not in expected or (
        value is not None
        and ((not isinstance(value, str) or value not in APPROVAL_MODES) if approval else type(value) is not bool)
    ):
        raise ValueError("invalidPreference")
