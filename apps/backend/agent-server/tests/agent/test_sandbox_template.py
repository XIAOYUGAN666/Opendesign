from __future__ import annotations

import json

import pytest

from app.project_runtime.sandbox.template import (
    SandboxTemplateError,
    TemplateIdentity,
    load_template_identity,
)


def test_template_identity_rejects_unpinned_or_malformed_values() -> None:
    with pytest.raises(SandboxTemplateError, match="SANDBOX_TEMPLATE_INVALID"):
        TemplateIdentity("", "a" * 64)
    with pytest.raises(SandboxTemplateError, match="SANDBOX_TEMPLATE_INVALID"):
        TemplateIdentity("workspace-tools-v1", "not-a-fingerprint")


def test_template_manifest_is_loaded_as_a_strict_deployment_contract(tmp_path) -> None:
    path = tmp_path / "deployment" / "sandbox-template.json"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "templateId": "workspace-tools-v1",
                "fingerprint": "a" * 64,
            }
        ),
        encoding="utf-8",
    )

    identity = load_template_identity({"AGENT_SERVER_TEMPLATE_MANIFEST": str(path)})

    assert identity == TemplateIdentity("workspace-tools-v1", "a" * 64)


def test_missing_template_manifest_disables_creation_without_guessing_a_default() -> None:
    assert load_template_identity({}) is None


def test_template_manifest_rejects_unknown_fields(tmp_path) -> None:
    path = tmp_path / "sandbox-template.json"
    path.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "templateId": "workspace-tools-v1",
                "fingerprint": "a" * 64,
                "sandboxId": "must-not-be-here",
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SandboxTemplateError, match="SANDBOX_TEMPLATE_INVALID"):
        load_template_identity({"AGENT_SERVER_TEMPLATE_MANIFEST": str(path)})
