from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
WORKSPACE = ROOT.parents[1]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(schema_name: str, example_name: str) -> None:
    schema = load_json(SCHEMAS / schema_name)
    example = load_json(EXAMPLES / example_name)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(example)


def validate_path(schema_name: str, data_path: Path) -> None:
    schema = load_json(SCHEMAS / schema_name)
    data = load_json(data_path)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(data)


def test_dlubal_rfem_manifest_matches_schema() -> None:
    validate("mcp-server-manifest.schema.json", "dlubal-rfem.manifest.json")


def test_real_dlubal_rfem_manifest_matches_schema() -> None:
    validate_path(
        "mcp-server-manifest.schema.json",
        WORKSPACE / "packages" / "mcp-servers" / "dlubal-rfem" / "manifest.json",
    )


def test_tool_registry_snapshot_matches_schema() -> None:
    validate("tool-registry.schema.json", "tool-registry.current.json")
