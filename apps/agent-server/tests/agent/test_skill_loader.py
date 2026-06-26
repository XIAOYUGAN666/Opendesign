from __future__ import annotations

from pathlib import Path

from app.agent.skill_loader import SKILLS_PATH, create_skills_config


def test_skills_config_uses_packaged_agent_skills() -> None:
    config = create_skills_config()

    assert config.skills == ["/skills/"]
    assert Path(config.root_dir) == SKILLS_PATH.parent
    assert config.skills_dir == SKILLS_PATH
    assert ".agents" not in str(config.skills_dir)


def test_dlubal_rfem_skill_is_generic_and_single_scope() -> None:
    content = (SKILLS_PATH / "dlubal_rfem" / "SKILL.md").read_text(encoding="utf-8")

    assert "name: dlubal-rfem" in content
    assert "side-effect tools must go through the governed executor" in content
    assert "timber gridshell" not in content.lower()
    assert not (SKILLS_PATH / "rfem_modeling").exists()
