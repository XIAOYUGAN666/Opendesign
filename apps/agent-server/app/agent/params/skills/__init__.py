from __future__ import annotations

from pathlib import Path


AGENT_SERVER_ROOT = Path(__file__).resolve().parents[4]
SKILLS_DIR = AGENT_SERVER_ROOT / "skills"
SKILLS_MOUNT = "/skills/"


def create_skills_param() -> list[str]:
    return [SKILLS_MOUNT]
