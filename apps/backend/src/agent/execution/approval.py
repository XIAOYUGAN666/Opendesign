from __future__ import annotations

from langgraph.types import interrupt

from src.agent.approvals.interrupts import ApprovalActionRequest, ApprovalDisplay
from src.agent.approvals.types import ActionIdentity, canonical_hash
from src.agent.execution.contracts_generated import ExecutionEvent1

NETWORK_APPROVAL_NAME = "approve_network"


def request_network_decision(identity: ActionIdentity, event: ExecutionEvent1) -> bool:
    key = canonical_hash({"identity": identity.storage_value(), "request": str(event.request_id)})
    display = ApprovalActionRequest(
        tool_call_id=identity.tool_call_id,
        action_hash=key,
        display=ApprovalDisplay(
            title="访问网络",
            summary="命令正在等待连接。",
            detail=f"{event.host[:400]}:{event.port}",
        ),
        reason="是否允许这次连接？",
        allowed_options=("deny", "once"),
    )
    pending = {
        "action_requests": [{"name": NETWORK_APPROVAL_NAME, "args": display.model_dump(mode="json"), "description": display.reason}],
        "review_configs": [{"action_name": NETWORK_APPROVAL_NAME, "allowed_decisions": ["approve", "reject"]}],
    }
    while True:
        # LangGraph replays previous interrupts when resuming a node. Network
        # events already answered by the runner are skipped by its receipt reader.
        response = interrupt(pending)
        if isinstance(response, dict) and response.get("network_action_hash") == key:
            decisions = response.get("decisions")
            return isinstance(decisions, list) and decisions == [{"type": "approve"}]
