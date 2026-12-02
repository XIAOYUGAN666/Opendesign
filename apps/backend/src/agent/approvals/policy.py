from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.agent.approvals.grants import (
    ExactActionGrantDescriptor,
    GrantDescriptor,
    ThreadApprovalGrant,
    matches_thread_grant,
)
from src.agent.approvals.presentation import safe_display_for
from src.agent.approvals.types import NormalizedAction
from src.agent.execution.contracts_generated import PreparedExecution
from src.agent.permission_profile.types import PermissionProfile
from src.agent.plugins.discovery_contract import PLUGIN_DISCOVERY_TOOL_NAME
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.subagents.collaboration.tasks import (
    COLLABORATION_TOOL_NAMES,
    KNOWLEDGE_TASK_TOOL_NAMES,
)
from src.agent.tools.user_input_contract import USER_INPUT_TOOLS

PolicyRouteKind = Literal["allow", "human", "review", "deny"]


@dataclass(frozen=True, slots=True)
class PermissionPolicyDecision:
    route: PolicyRouteKind
    reason_code: str
    grant_descriptor: GrantDescriptor | None


class PermissionPolicy:
    """Pure profile policy; every model tool has already been normalized."""

    schema_version = 1

    def evaluate(
        self,
        *,
        profile: PermissionProfile,
        action: NormalizedAction,
        effective: EffectiveRunContext,
        matching_grant: ThreadApprovalGrant | None,
        native_preparation: PreparedExecution | None = None,
    ) -> PermissionPolicyDecision:
        if effective.permission_profile != profile:
            return PermissionPolicyDecision("deny", "PROFILE_CONTEXT_MISMATCH", None)
        if action.kind == "permissions":
            route: PolicyRouteKind = {"ask_user": "human", "auto_review": "review", "full_access": "allow"}[profile]
            return PermissionPolicyDecision(route, "PERMISSION_SCOPE_REQUESTED", None)
        if action.kind == "internal":
            return (
                PermissionPolicyDecision("allow", "INTERNAL_CHECKPOINT_ALLOWED", None)
                if action.tool_name == "write_todos"
                or (action.tool_name in USER_INPUT_TOOLS and action.risk == "read_only")
                or (action.tool_name == PLUGIN_DISCOVERY_TOOL_NAME and action.risk == "read_only")
                or (action.tool_name in KNOWLEDGE_TASK_TOOL_NAMES | COLLABORATION_TOOL_NAMES and action.risk == "read_only")
                or (
                    action.tool_name == "task"
                    and action.normalized_payload.get("subagentType")
                    == "knowledge-researcher"
                    and action.risk == "read_only"
                )
                else PermissionPolicyDecision("deny", "CONTROL_ACTION_DENIED", None)
            )
        if action.kind == "web_read":
            if not effective.web_access_enabled:
                return PermissionPolicyDecision("deny", "WEB_ACCESS_DISABLED", None)
            if safe_display_for(tool_call={}, action=action) is None:
                return PermissionPolicyDecision("deny", "WEB_ARGUMENTS_UNSAFE", None)
        if action.kind not in {"file_read", "file_write", "execute", "mcp", "web_read"}:
            return PermissionPolicyDecision("deny", "ACTION_UNNORMALIZABLE", None)
        if action.kind == "mcp" and action.tool_identity is None:
            return PermissionPolicyDecision("deny", "MCP_IDENTITY_UNAVAILABLE", None)
        if (
            action.kind == "mcp"
            and action.normalized_payload.get("toolApprovalPreference") == "block"
        ):
            return PermissionPolicyDecision("deny", "PLUGIN_TOOL_BLOCKED", None)
        if action.kind == "mcp":
            preference = action.normalized_payload.get("toolApprovalPreference")
            if preference == "prompt" or preference == "writes" and action.risk != "read_only":
                return PermissionPolicyDecision(
                    "human", "HUMAN_REVIEW_REQUIRED", None,
                )
        if native_preparation is not None:
            if action.kind not in {"file_read", "file_write", "execute"}:
                return PermissionPolicyDecision("deny", "ACTION_UNNORMALIZABLE", None)
            if native_preparation.decision == "forbidden":
                return PermissionPolicyDecision("deny", "NATIVE_RULE_FORBIDDEN", None)
            if native_preparation.decision == "needsHumanApproval":
                return PermissionPolicyDecision("human", "HUMAN_REVIEW_REQUIRED", None)
            if native_preparation.decision == "needsApproval" and profile == "full_access":
                return PermissionPolicyDecision("deny", "NATIVE_RULE_FORBIDDEN", None)
        if matching_grant is not None and matches_thread_grant(
            grant=matching_grant, action=action, effective=effective
        ):
            return PermissionPolicyDecision(
                "allow", "THREAD_GRANT_MATCHED", matching_grant.descriptor
            )
        if native_preparation is not None and native_preparation.decision == "allow":
            return PermissionPolicyDecision("allow", "BASELINE_ACTION_ALLOWED", None)
        if native_preparation is None and action.kind != "web_read" and (
            action.kind in {"file_read", "file_write"} or action.risk == "read_only"
        ):
            return PermissionPolicyDecision("allow", "BASELINE_ACTION_ALLOWED", None)
        if profile == "full_access":
            return PermissionPolicyDecision("allow", "FULL_ACCESS_POLICY_BRANCH", None)
        if profile == "ask_user":
            return PermissionPolicyDecision(
                "human",
                "HUMAN_REVIEW_REQUIRED",
                ExactActionGrantDescriptor(
                    normalized_action_hash=action.normalized_action_hash
                ),
            )
        if profile == "auto_review":
            return PermissionPolicyDecision("review", "AUTOMATIC_REVIEW_REQUIRED", None)
        return PermissionPolicyDecision("deny", "PROFILE_UNAVAILABLE", None)
