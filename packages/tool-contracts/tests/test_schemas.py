from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
WORKSPACE = ROOT.parents[1]
OPENAI_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def load_json(path: Path) -> Any:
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


def test_real_dlubal_rfem_manifest_tool_names_are_openai_function_compatible() -> None:
    manifest = load_json(
        WORKSPACE / "packages" / "mcp-servers" / "dlubal-rfem" / "manifest.json"
    )

    assert all(
        OPENAI_TOOL_NAME_PATTERN.fullmatch(tool["name"])
        for tool in manifest["tools"]
    )


def test_legacy_governance_contracts_are_removed() -> None:
    removed_schema_names = (
        ("capability-", "registry.schema.json"),
        ("tool-", "runtime-state.schema.json"),
        ("harness-", "policy.schema.json"),
        ("workflow-", "profile.schema.json"),
        ("provider-", "manifest.schema.json"),
        ("trace-", "contract.schema.json"),
    )
    removed_example_names = (
        ("capability-", "registry.example.json"),
        ("tool-", "runtime-state.example.json"),
        ("harness-", "policy.example.json"),
        ("workflow-", "profile.example.json"),
        ("provider-", "manifest.example.json"),
        ("trace-", "contract.example.json"),
    )

    for prefix, suffix in removed_schema_names:
        name = f"{prefix}{suffix}"
        assert not (SCHEMAS / name).exists(), name

    for prefix, suffix in removed_example_names:
        name = f"{prefix}{suffix}"
        assert not (EXAMPLES / name).exists(), name


def test_interrupt_payload_matches_schema() -> None:
    validate("interrupt-payload.schema.json", "interrupt-payload.example.json")


def test_eval_case_matches_schema() -> None:
    validate("eval-case.schema.json", "eval-case.example.json")
