from __future__ import annotations

from pathlib import Path

from app.agent.skill_loader import SKILLS_PATH, create_skills_config


def test_skills_config_uses_packaged_agent_skills() -> None:
    config = create_skills_config()

    assert config.skills == ["/skills/"]
    assert Path(config.root_dir) == SKILLS_PATH.parent
    assert config.skills_dir == SKILLS_PATH
    assert ".agents" not in str(config.skills_dir)


def test_skills_include_rfem_modeling_template() -> None:
    config = create_skills_config()

    assert (Path(config.skills_dir) / "rfem_modeling" / "SKILL.md").exists()
