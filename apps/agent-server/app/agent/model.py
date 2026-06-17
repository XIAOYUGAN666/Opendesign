from __future__ import annotations

import os


def get_model_name() -> str:
    return os.environ.get("OPENDESIGN_MODEL", "openai:gpt-5.4-mini")
