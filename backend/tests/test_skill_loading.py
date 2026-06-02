from __future__ import annotations

from pathlib import Path

from app.agent.tools.skills import SkillRegistry, build_load_skill_tool


def _write_skill(skills_dir: Path, slug: str, content: str) -> None:
    skill_dir = skills_dir / slug
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")


def test_skill_registry_scans_skill_manifests_and_catalog_contains_only_metadata(tmp_path):
    skills_dir = tmp_path / "skills"
    _write_skill(
        skills_dir,
        "code-review",
        """---
name: code-review
description: Review code for regressions before shipping.
---
# Code Review

FULL BODY SHOULD ONLY LOAD ON DEMAND.
""",
    )

    registry = SkillRegistry(skills_dir)

    skills = registry.scan()
    catalog = registry.catalog()

    assert [skill.name for skill in skills] == ["code-review"]
    assert skills[0].description == "Review code for regressions before shipping."
    assert "- code-review: Review code for regressions before shipping." in catalog
    assert "FULL BODY SHOULD ONLY LOAD ON DEMAND" not in catalog


def test_skill_registry_handles_missing_or_empty_directory(tmp_path):
    registry = SkillRegistry(tmp_path / "missing-skills")

    assert registry.scan() == []
    assert registry.catalog() == ""
    assert registry.load("anything") == "Skill not found: anything"


def test_load_skill_returns_content_by_registered_name_not_path(tmp_path):
    skills_dir = tmp_path / "skills"
    _write_skill(
        skills_dir,
        "safe",
        """---
name: safe
description: Safe skill.
---
# Safe

Use this content.
""",
    )
    outside = tmp_path / "outside.md"
    outside.write_text("outside secret", encoding="utf-8")
    registry = SkillRegistry(skills_dir)
    tool = build_load_skill_tool(registry)

    loaded = tool.invoke({"name": "safe"})
    blocked = tool.invoke({"name": "../outside"})

    assert "Use this content." in loaded
    assert blocked == "Skill not found: ../outside"
    assert "outside secret" not in blocked


def test_load_skill_tool_schema_exposes_only_skill_name(tmp_path):
    tool = build_load_skill_tool(SkillRegistry(tmp_path / "skills"))

    assert set(tool.args) == {"name"}
