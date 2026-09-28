from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.workspace_runtime.sandbox.policy import (
    SANDBOX_RETENTION_POLICY_ENV,
    SandboxRetentionPolicy,
)


def _payload() -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "idleGraceSeconds": 120,
        "maxLiveInstances": 6,
        "followUpGapSamples": 20,
        "followUpGapP50Seconds": 45,
        "followUpGapP75Seconds": 120,
        "followUpGapP95Seconds": 480,
        "simultaneousLiveSamples": 20,
        "simultaneousLiveP50": 3,
        "simultaneousLiveP95": 5,
        "providerQuota": 12,
        "estimatedMonthlyIdleCostUsd": 19.75,
        "measuredAt": "2026-09-24",
    }


def test_policy_accepts_measured_limits_and_rejects_unmeasured_or_inconsistent_values():
    accepted = SandboxRetentionPolicy.model_validate_json(json.dumps(_payload()))
    assert accepted.idle_grace_seconds == 120
    assert accepted.max_live_instances == 6

    too_few_samples = _payload()
    too_few_samples["followUpGapSamples"] = 19
    with pytest.raises(ValidationError):
        SandboxRetentionPolicy.model_validate_json(json.dumps(too_few_samples))

    mismatched_cap = _payload()
    mismatched_cap["maxLiveInstances"] = 7
    with pytest.raises(ValidationError):
        SandboxRetentionPolicy.model_validate_json(json.dumps(mismatched_cap))

    zero_quota = _payload()
    zero_quota["providerQuota"] = 0
    with pytest.raises(ValidationError):
        SandboxRetentionPolicy.model_validate_json(json.dumps(zero_quota))


def test_missing_or_invalid_private_policy_disables_runtime_sandbox_creation():
    assert SandboxRetentionPolicy.from_environment({}) is None
    assert (
        SandboxRetentionPolicy.from_environment(
            {SANDBOX_RETENTION_POLICY_ENV: json.dumps({"schemaVersion": 1})}
        )
        is None
    )
