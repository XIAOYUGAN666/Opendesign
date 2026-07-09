from __future__ import annotations

from pathlib import Path


AGENT_SERVER_ROOT = Path(__file__).resolve().parents[4]
MEMORIES_DIR = AGENT_SERVER_ROOT / "memories"
MEMORIES_MOUNT = "/memories/"
DEFAULT_MEMORY_PATH = f"{MEMORIES_MOUNT}AGENTS.md"
