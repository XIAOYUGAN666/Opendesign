"""Resolve a Skill reference without reopening other skill files."""

from pathlib import Path

from ..package.manifest import package_path
from ..package.trust import digest
from .inventory import Skill


def resolve_skill(root: Path, skill: Skill, signed_files: dict[str, str]) -> str:
    root = root.resolve(strict=True)
    path = root.joinpath(*package_path(skill.relative_path)).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("invalidSkillResource")
    content = path.read_bytes()
    if digest(content) != signed_files.get(skill.relative_path):
        raise ValueError("invalidSkillResource")
    return content.decode("utf-8")
