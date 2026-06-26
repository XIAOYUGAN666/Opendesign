from langchain_core.messages import HumanMessage

from app.agent.governance.intent import normalize_intent


def test_normalize_rfem_steel_i_beam_create_intent() -> None:
    result = normalize_intent(
        [HumanMessage(content="在 RFEM 中新建一个 1 米长的工字钢梁")]
    )

    assert result["operation"] == "create"
    assert result["targetSystem"] == "rfem"
    assert result["targetObject"] == "steel_i_beam"
    assert result["taskDepth"] == "execute_initial_action"
    assert result["sideEffectExpected"] is True
    assert result["parameters"]["lengthMeters"] == 1.0


def test_normalize_open_explanation_has_no_side_effect() -> None:
    result = normalize_intent([HumanMessage(content="解释一下工字钢梁是什么")])

    assert result["operation"] == "answer"
    assert result["sideEffectExpected"] is False
