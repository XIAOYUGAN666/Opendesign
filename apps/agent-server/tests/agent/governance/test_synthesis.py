from langchain_core.messages import AIMessage, HumanMessage

from app.agent.governance.synthesis import synthesize_response
from app.agent.governance.state import GovernanceState


def test_synthesis_returns_existing_final_response() -> None:
    state: GovernanceState = {
        "messages": [HumanMessage(content="状态")],
        "route": "provider_status",
        "finalResponse": "当前 RFEM provider 已停止。",
    }

    result = synthesize_response(state)

    assert result["finalResponse"] == "当前 RFEM provider 已停止。"
    assert result["messages"] == [AIMessage(content="当前 RFEM provider 已停止。")]


def test_synthesis_reports_stable_error_class() -> None:
    state: GovernanceState = {
        "messages": [HumanMessage(content="南京天气")],
        "route": "software_read",
        "errorClass": "provider_stopped",
    }

    result = synthesize_response(state)

    assert result["finalResponse"] == "请求未执行：provider_stopped"
    assert result["messages"] == [AIMessage(content="请求未执行：provider_stopped")]


def test_synthesis_does_not_duplicate_existing_final_ai_message() -> None:
    state: GovernanceState = {
        "messages": [
            HumanMessage(content="状态"),
            AIMessage(content="当前 RFEM provider 已停止。"),
        ],
        "route": "provider_status",
        "finalResponse": "当前 RFEM provider 已停止。",
    }

    assert synthesize_response(state) == {"finalResponse": "当前 RFEM provider 已停止。"}


def test_synthesis_promotes_last_ai_message_when_final_response_missing() -> None:
    result = synthesize_response(
        {"messages": [AIMessage(content="我先读取 RFEM 建模技能的完整说明。")]}
    )

    assert result["finalResponse"] == "我先读取 RFEM 建模技能的完整说明。"
