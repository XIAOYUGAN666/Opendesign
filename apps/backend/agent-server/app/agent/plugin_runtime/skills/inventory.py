"""Discover only skills contained within the verified installed package."""

from dataclasses import dataclass
import hashlib
import re
from pathlib import Path

from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY


@dataclass(frozen=True, slots=True)
class Skill:
    id: str
    plugin_id: str
    relative_path: str
    title: str
    description: str = ""

    @property
    def source_id(self) -> str:
        package = self.plugin_id.rsplit("@", 1)[0]
        origin = f"{OFFICIAL_REPOSITORY_IDENTITY}\0{package}"
        return "plugin-" + hashlib.sha256(origin.encode()).hexdigest()[:16]


def inventory(root: Path, plugin_id: str, signed_files: dict[str, str]) -> tuple[Skill, ...]:
    skills = []
    for path in sorted(signed_files):
        if not path.startswith("skills/") or not path.endswith("/SKILL.md"):
            continue
        resolved = (root / path).resolve()
        if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
            continue
        title = resolved.parent.name
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", title):
            continue
        with resolved.open("rb") as stream:
            prefix = stream.read(65536).decode("utf-8", errors="replace").split("---", 2)
        description = ""
        if len(prefix) == 3:
            description = next((line.removeprefix("description:").strip() for line in prefix[1].splitlines()
                                if line.startswith("description:")), "")
        skill = Skill("", plugin_id, path, title, description)
        skills.append(Skill(f"{skill.source_id}--{skill.title}", plugin_id, path, title, description))
    return tuple(skills)
