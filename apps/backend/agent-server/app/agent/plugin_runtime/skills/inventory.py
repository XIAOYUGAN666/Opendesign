"""Discover only skills contained within the verified installed package."""

from dataclasses import dataclass
from pathlib import Path

from ..package.trust import canonical_bytes, digest


@dataclass(frozen=True, slots=True)
class Skill:
    id: str
    plugin_id: str
    relative_path: str
    title: str


def inventory(root: Path, plugin_id: str, signed_files: dict[str, str]) -> tuple[Skill, ...]:
    skills = []
    for path in sorted(signed_files):
        if not path.startswith("skills/") or not path.endswith("/SKILL.md"):
            continue
        resolved = (root / path).resolve()
        if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
            continue
        identity = digest(canonical_bytes([plugin_id, path]))
        skills.append(Skill(identity, plugin_id, path, resolved.parent.name))
    return tuple(skills)
