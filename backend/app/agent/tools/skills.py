from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from langchain_core.tools import StructuredTool

LOAD_SKILL_TOOL_NAME = "load_skill"
DEFAULT_SKILL_CATALOG_MAX_CHARS = 8000


@dataclass(frozen=True, slots=True)
class Skill:
    name: str
    description: str
    content: str
    manifest_path: Path


def default_skills_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "skills"


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1].strip()
    return value


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    closing_index: int | None = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            closing_index = index
            break

    if closing_index is None:
        return {}, text

    meta: dict[str, str] = {}
    for line in lines[1:closing_index]:
        key, separator, value = line.partition(":")
        if not separator:
            continue
        key = key.strip()
        if key not in {"name", "description"}:
            continue
        meta[key] = _strip_quotes(value)

    body = "\n".join(lines[closing_index + 1 :]).strip()
    return meta, body


def _first_meaningful_line(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
        return stripped
    return ""


def parse_skill_manifest(text: str, *, fallback_name: str, manifest_path: Path) -> Skill:
    meta, body = _parse_frontmatter(text)
    name = str(meta.get("name") or fallback_name).strip() or fallback_name
    description = str(meta.get("description") or _first_meaningful_line(body)).strip()
    return Skill(
        name=name,
        description=description,
        content=text,
        manifest_path=manifest_path,
    )


class SkillRegistry:
    def __init__(
        self,
        skills_dir: Path | str,
        *,
        catalog_max_chars: int = DEFAULT_SKILL_CATALOG_MAX_CHARS,
    ) -> None:
        self.skills_dir = Path(skills_dir)
        self.catalog_max_chars = max(1, int(catalog_max_chars))
        self._skills_by_name: dict[str, Skill] | None = None

    def scan(self) -> list[Skill]:
        skills: list[Skill] = []
        if not self.skills_dir.exists() or not self.skills_dir.is_dir():
            self._skills_by_name = {}
            return skills

        for entry in sorted(self.skills_dir.iterdir(), key=lambda path: path.name.lower()):
            if not entry.is_dir():
                continue
            manifest_path = entry / "SKILL.md"
            if not manifest_path.is_file():
                continue
            content = manifest_path.read_text(encoding="utf-8")
            skill = parse_skill_manifest(
                content,
                fallback_name=entry.name,
                manifest_path=manifest_path,
            )
            if skill.name:
                skills.append(skill)

        self._skills_by_name = {skill.name: skill for skill in skills}
        return skills

    def _skills(self) -> dict[str, Skill]:
        if self._skills_by_name is None:
            self.scan()
        return dict(self._skills_by_name or {})

    def catalog(self) -> str:
        lines = [
            f"- {skill.name}: {skill.description}"
            for skill in self._skills().values()
            if skill.description
        ]
        catalog = "\n".join(lines)
        if len(catalog) <= self.catalog_max_chars:
            return catalog
        return catalog[: self.catalog_max_chars].rstrip() + "\n... (skill catalog truncated)"

    def load(self, name: str) -> str:
        requested_name = str(name or "").strip()
        if not requested_name:
            return "Skill name is required."

        skill = self._skills().get(requested_name)
        if skill is None:
            return f"Skill not found: {requested_name}"
        return skill.content


def build_load_skill_tool(registry: SkillRegistry) -> StructuredTool:
    def load_skill(name: str) -> str:
        """Load the full SKILL.md content for a registered backend skill."""

        return registry.load(name)

    tool = StructuredTool.from_function(
        func=load_skill,
        name=LOAD_SKILL_TOOL_NAME,
        description=(
            "Load the full SKILL.md content for a registered OpenDesign backend skill "
            "by exact skill name. Use only after the skill catalog suggests the skill "
            "is relevant."
        ),
    )
    setattr(tool, "_opendesign_skill_registry", registry)
    return tool


def skill_catalog_from_tools(tools: list | tuple) -> str:
    for tool in tools:
        registry = getattr(tool, "_opendesign_skill_registry", None)
        if isinstance(registry, SkillRegistry):
            return registry.catalog()
    return ""
