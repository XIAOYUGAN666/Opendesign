from __future__ import annotations

from pathlib import Path


AGENT_SERVER_ROOT = Path(__file__).parents[4]
SKILLS_DIR = AGENT_SERVER_ROOT / "skills"
SKILLS_MOUNT = "/skills/"
