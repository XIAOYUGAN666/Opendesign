"""Export the skill control contract from Pydantic authorities."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic.json_schema import models_json_schema

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agent.params.skills.registry import (
    SkillActivationStatusV1,
    SkillActivationUpdateV1,
    SkillHostSnapshotV1,
)


def document() -> dict:
    models = [SkillHostSnapshotV1, SkillActivationUpdateV1, SkillActivationStatusV1]
    _, schema = models_json_schema([(model, "validation") for model in models], ref_template="#/components/schemas/{model}")
    definitions = schema.pop("$defs")
    return {
        "openapi": "3.1.0", "info": {"title": "Skill Runtime Control", "version": "1"},
        "paths": {
            "/skill-runtime/host-snapshot": {"put": {
                "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/SkillHostSnapshotV1"}}}},
                "responses": {"200": {"description": "Current activation status", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SkillActivationStatusV1"}}}}},
            }},
            "/skill-runtime/status": {"get": {"responses": {"200": {"description": "Current activation status", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SkillActivationStatusV1"}}}}}}},
            "/skill-runtime/skills/{skill_id}/activation": {"put": {
                "parameters": [{"name": "skill_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/SkillActivationUpdateV1"}}}},
                "responses": {"200": {"description": "Current activation status", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SkillActivationStatusV1"}}}}},
            }},
        },
        "components": {"schemas": definitions},
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "schema" / "skill-runtime.openapi.json"
    encoded = (json.dumps(document(), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if "--check" in sys.argv:
        if not path.exists() or path.read_bytes() != encoded:
            raise SystemExit("skill runtime schema is stale")
    else:
        path.write_bytes(encoded)
