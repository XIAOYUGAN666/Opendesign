from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.agent.params.context_schema.types import ApprovalMode

ToolPolicy = Literal["always_allow", "ask", "block"]
ToolRisk = Literal["read_only", "write", "destructive", "unknown"]
ApprovalOutcome = Literal["auto_allow", "auto_deny", "human_required", "blocked"]
ApprovalSource = Literal[
    "connector",
    "tool_policy",
    "reserved_action",
    "mode",
    "task_grant",
    "reviewer",
    "review_failure",
]
RiskCode = Literal[
    "PROMPT_INJECTION",
    "DATA_EXFILTRATION",
    "SECRET_EXPOSURE",
    "SCOPE_MISMATCH",
    "PRIVILEGE_ESCALATION",
    "POLICY_TAMPERING",
    "UNTRUSTED_INSTRUCTION",
    "AMBIGUOUS_ACTION",
    "REVIEW_FAILURE",
    "NONE",
]


@dataclass(frozen=True)
class ToolIdentity:
    connector_instance_id: str
    tool_name: str

    @property
    def key(self) -> str:
        return f"{self.connector_instance_id}:{self.tool_name}"


class TaskGrant(TypedDict):
    connector_instance_id: str
    tool_name: str
    granted_at: str


class ApprovalEvaluation(TypedDict):
    tool_call_id: str
    connector_instance_id: str
    tool_name: str
    adapter_tool_name: str
    mode: ApprovalMode
    outcome: ApprovalOutcome
    source: ApprovalSource
    risk: ToolRisk
    risk_codes: list[RiskCode]
    reason: str
    reserved_action: bool


class HumanApprovalResolution(TypedDict):
    tool_call_id: str
    decision: Literal["approve", "reject"]


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["allow", "ask", "deny"]
    risk_codes: list[RiskCode] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def validate_risk_codes(self) -> ReviewDecision:
        codes = set(self.risk_codes)
        if "REVIEW_FAILURE" in codes:
            raise ValueError("REVIEW_FAILURE is system-generated")
        if self.decision == "allow" and codes != {"NONE"}:
            raise ValueError("allow requires only NONE")
        if self.decision != "allow" and codes == {"NONE"}:
            raise ValueError("ask and deny require a concrete risk code")
        return self
