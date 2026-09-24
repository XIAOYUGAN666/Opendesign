from __future__ import annotations

import math
import os
from datetime import date
from typing import Mapping

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

SANDBOX_RETENTION_POLICY_ENV = "TASK_SANDBOX_RETENTION_POLICY_JSON"


class SandboxRetentionPolicy(BaseModel):
    """Deployment measurements and the retention limits derived from them."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: int = Field(alias="schemaVersion", ge=1, le=1)
    idle_grace_seconds: int = Field(alias="idleGraceSeconds", ge=1, lt=1800)
    max_live_instances: int = Field(alias="maxLiveInstances", ge=1)
    follow_up_gap_samples: int = Field(alias="followUpGapSamples", ge=20)
    follow_up_gap_p50_seconds: float = Field(alias="followUpGapP50Seconds", ge=0)
    follow_up_gap_p75_seconds: float = Field(alias="followUpGapP75Seconds", ge=0)
    follow_up_gap_p95_seconds: float = Field(alias="followUpGapP95Seconds", ge=0)
    simultaneous_live_samples: int = Field(alias="simultaneousLiveSamples", ge=20)
    simultaneous_live_p50: float = Field(alias="simultaneousLiveP50", ge=0)
    simultaneous_live_p95: float = Field(alias="simultaneousLiveP95", ge=0)
    provider_quota: int = Field(alias="providerQuota", ge=1)
    estimated_monthly_idle_cost_usd: float = Field(
        alias="estimatedMonthlyIdleCostUsd", ge=0
    )
    measured_at: date = Field(alias="measuredAt")

    @model_validator(mode="after")
    def validate_derived_limits(self) -> SandboxRetentionPolicy:
        expected_grace = min(1799, max(1, math.ceil(self.follow_up_gap_p75_seconds)))
        expected_cap = min(
            self.provider_quota,
            max(1, math.ceil(self.simultaneous_live_p95) + 1),
        )
        if self.idle_grace_seconds != expected_grace:
            raise ValueError("idle grace does not match the measured p75")
        if self.max_live_instances != expected_cap:
            raise ValueError("live cap does not match measured p95 and quota")
        return self

    @classmethod
    def from_environment(
        cls, environment: Mapping[str, str] | None = None
    ) -> SandboxRetentionPolicy | None:
        source = os.environ if environment is None else environment
        raw = source.get(SANDBOX_RETENTION_POLICY_ENV, "").strip()
        if not raw:
            return None
        try:
            return cls.model_validate_json(raw)
        except (ValueError, ValidationError, TypeError):
            return None
