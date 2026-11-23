"""Persisted plugin preference targets and configuration receipts."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

PreferenceTarget = tuple[str, ...]
PreferenceValue = str | bool
ApprovalMode = Literal["auto", "prompt", "writes"]
APPROVAL_MODES = frozenset(get_args(ApprovalMode))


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
    approval = (
        (kind == "server" and len(target) == 4 or kind == "tool" and len(target) == 5)
        and target[-1] == "approval"
    )
    expected = {"plugin": {2, 3}, "skill": {3}, "subagent": {3}, "server": {3}, "tool": {4}}.get(kind, set())
    length = len(target) - int(approval)
    if length not in expected or (
        value is not None
        and ((not isinstance(value, str) or value not in APPROVAL_MODES) if approval else type(value) is not bool)
    ):
        raise ValueError("invalidPreference")
    if kind == "subagent" and (target[1].count("@") != 1 or not all(target[1].split("@"))):
        raise ValueError("invalidPreference")
