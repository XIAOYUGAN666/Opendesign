from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deepagents.backends import FilesystemBackend


SKILLS_PATH = Path(__file__).resolve().parent / "skills"


@dataclass(frozen=True)
class SkillsConfig:
    root_dir: Path
    skills_dir: Path
    skills: list[str]


def create_skills_config() -> SkillsConfig:
    validate_skills(SKILLS_PATH)
    return SkillsConfig(
        root_dir=SKILLS_PATH.parent,
        skills_dir=SKILLS_PATH,
        skills=["/skills/"],
    )


def create_skills_backend() -> tuple[Any, list[str]]:
    config = create_skills_config()
    return FilesystemBackend(root_dir=config.root_dir, virtual_mode=True), config.skills


def validate_skills(skills_dir: Path = SKILLS_PATH) -> None:
    if not skills_dir.exists():
        raise FileNotFoundError(f"OpenDesign skills directory is missing: {skills_dir}")
    for skill_dir in skills_dir.iterdir():
        if not skill_dir.is_dir():
            continue
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            raise FileNotFoundError(f"OpenDesign skill is missing SKILL.md: {skill_dir}")
        content = skill_file.read_text(encoding="utf-8")
        if not content.startswith("---"):
            raise ValueError(f"OpenDesign skill is missing YAML frontmatter: {skill_file}")
        if "name:" not in content or "description:" not in content:
            raise ValueError(
                f"OpenDesign skill frontmatter must include name and description: {skill_file}"
            )
