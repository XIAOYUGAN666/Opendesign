from __future__ import annotations

from app.agent.governance.state import GovernanceState


def synthesize_response(state: GovernanceState) -> dict[str, str]:
    final_response = state.get("finalResponse")
    if final_response:
        return {"finalResponse": final_response}
    error_class = state.get("errorClass")
    if error_class:
        return {"finalResponse": f"请求未执行：{error_class}"}
    return {"finalResponse": ""}
