"""Discover only skills contained within the verified installed package."""

from dataclasses import dataclass
import hashlib
import re
from pathlib import Path

from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.trust import digest


@dataclass(frozen=True, slots=True)
class Skill:
    id: str
    plugin_id: str
    relative_path: str
    title: str
    description: str = ""
    label: str = ""

    @property
    def display_name(self) -> str:
        return self.label or self.title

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
            content = stream.read(8 * 1024 * 1024 + 1)
        if len(content) > 8 * 1024 * 1024 or digest(content) != signed_files[path]:
            raise ValueError("invalidPackageResource")
        prefix = content[:65536].decode("utf-8", errors="replace").split("---", 2)
        description = ""
        label = ""
        if len(prefix) == 3:
            description = next((line.removeprefix("description:").strip() for line in prefix[1].splitlines()
                                if line.startswith("description:")), "")
            frontmatter = "\n".join(prefix[1].splitlines()) + "\n"
            metadata = re.search(r"(?m)^metadata:[ \t]*\n((?:[ \t]+[^\n]*\n)*)", frontmatter)
            if metadata:
                name = re.search(r"(?m)^  display-name:[ \t]*([^\r\n]{1,120})$", metadata[1])
                label = name[1].strip() if name else ""
        skill = Skill("", plugin_id, path, title, description, label)
        skills.append(Skill(f"{skill.source_id}--{title}", plugin_id, path, title, description, label))
    return tuple(skills)
