from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
WORKSPACE = ROOT.parents[1]
OPENAI_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_example(example_name: str) -> dict:
    return load_json(EXAMPLES / example_name)


def validate_instance(schema_name: str, instance: dict) -> None:
    schema = load_json(SCHEMAS / schema_name)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(instance)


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


def test_tool_registry_snapshot_matches_schema() -> None:
    validate("tool-registry.schema.json", "tool-registry.current.json")


def test_capability_registry_matches_schema() -> None:
    validate("capability-registry.schema.json", "capability-registry.example.json")


def test_tool_runtime_state_matches_schema() -> None:
    validate("tool-runtime-state.schema.json", "tool-runtime-state.example.json")


def test_provider_manifest_matches_schema() -> None:
    validate("provider-manifest.schema.json", "provider-manifest.example.json")


def test_harness_policy_matches_schema() -> None:
    validate("harness-policy.schema.json", "harness-policy.example.json")


def test_workflow_profile_matches_schema() -> None:
    validate("workflow-profile.schema.json", "workflow-profile.example.json")


def test_interrupt_payload_matches_schema() -> None:
    validate("interrupt-payload.schema.json", "interrupt-payload.example.json")


def test_trace_contract_matches_schema() -> None:
    validate("trace-contract.schema.json", "trace-contract.example.json")


def test_eval_case_matches_schema() -> None:
    validate("eval-case.schema.json", "eval-case.example.json")


def test_provider_manifest_requires_capability_metadata() -> None:
    invalid = load_example("provider-manifest.example.json")
    del invalid["capabilities"][0]["domain"]
    with pytest.raises(ValidationError):
        validate_instance("provider-manifest.schema.json", invalid)


def test_runtime_tool_requires_capability_id() -> None:
    invalid = load_example("tool-runtime-state.example.json")
    del invalid["tools"][0]["capabilityId"]
    with pytest.raises(ValidationError):
        validate_instance("tool-runtime-state.schema.json", invalid)
