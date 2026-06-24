from app.agent.governance.synthesis import synthesize_response
from app.agent.governance.state import GovernanceState


def test_synthesis_returns_existing_final_response() -> None:
    state: GovernanceState = {
        "route": "provider_status",
        "finalResponse": "当前 RFEM provider 已停止。",
    }

    assert synthesize_response(state) == {"finalResponse": "当前 RFEM provider 已停止。"}


def test_synthesis_reports_stable_error_class() -> None:
    state: GovernanceState = {
        "route": "software_read",
        "errorClass": "provider_stopped",
    }

    assert synthesize_response(state) == {
        "finalResponse": "请求未执行：provider_stopped"
    }
