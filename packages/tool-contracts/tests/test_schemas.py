from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(schema_name: str, example_name: str) -> None:
    schema = load_json(SCHEMAS / schema_name)
    example = load_json(EXAMPLES / example_name)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(example)


def test_dlubal_rfem_manifest_matches_schema() -> None:
    validate("mcp-server-manifest.schema.json", "dlubal-rfem.manifest.json")


def test_tool_registry_snapshot_matches_schema() -> None:
    validate("tool-registry.schema.json", "tool-registry.current.json")
