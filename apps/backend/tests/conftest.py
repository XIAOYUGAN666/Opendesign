from __future__ import annotations

import json

import pytest

from src.agent.workspace.sandbox.policy import SANDBOX_RETENTION_POLICY_ENV

pytest_plugins = ("tests.support.api_fixtures",)

_DETERMINISTIC_TEST_POLICY = {
    "schemaVersion": 1,
    "idleGraceSeconds": 60,
    "maxLiveInstances": 3,
    "followUpGapSamples": 20,
    "followUpGapP50Seconds": 20,
    "followUpGapP75Seconds": 60,
    "followUpGapP95Seconds": 120,
    "simultaneousLiveSamples": 20,
    "simultaneousLiveP50": 1,
    "simultaneousLiveP95": 2,
    "providerQuota": 10,
    "estimatedMonthlyIdleCostUsd": 0,
    "measuredAt": "2026-09-24",
}


@pytest.fixture(autouse=True)
def measured_sandbox_policy_for_deterministic_tests(monkeypatch, request):
    """Keep deterministic lifecycle tests independent from deployment measurements."""
    if "live" in request.node.path.parts:
        monkeypatch.delenv(SANDBOX_RETENTION_POLICY_ENV, raising=False)
        return
    monkeypatch.setenv(
        SANDBOX_RETENTION_POLICY_ENV,
        json.dumps(_DETERMINISTIC_TEST_POLICY, separators=(",", ":")),
    )
