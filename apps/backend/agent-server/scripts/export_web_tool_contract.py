"""Export public web intent and evidence from their authoritative Python types."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.tools.schemas import WebReadArtifactV1


if __name__ == "__main__":
    print(json.dumps({
        "runtimeContext": AgentRuntimeContext.model_json_schema(),
        "artifact": WebReadArtifactV1.model_json_schema(),
    }, ensure_ascii=False, separators=(",", ":")))
