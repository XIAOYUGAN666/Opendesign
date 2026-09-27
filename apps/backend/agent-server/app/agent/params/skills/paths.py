from __future__ import annotations

from pathlib import Path


SKILLS_MOUNT = "/skills/"
_EMPTY_SKILLS_DIR = Path(__file__).parents[4] / ".langgraph_api" / "skills" / "empty"


def managed_empty_skills_dir() -> Path:
    # Graph runs pass their immutable snapshot explicitly. The standalone backend
    # fallback only needs an inert path, and must not touch the filesystem on an event loop.
    return _EMPTY_SKILLS_DIR
