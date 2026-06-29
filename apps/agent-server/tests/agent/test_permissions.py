from app.agent.params.interrupt_on import create_interrupt_on
from app.agent.params.interrupt_on.policy import SIDE_EFFECT_TOOL_PREFIXES


def test_side_effect_tools_require_official_decisions() -> None:
    interrupt_on = create_interrupt_on(
        [
            "read_file",
            "dlubal_rfem_get_active_model_info",
            "dlubal_rfem_update_object",
            "dlubal_rfem_delete_object",
            "write_file",
        ]
    )

    assert "read_file" not in interrupt_on
    assert "dlubal_rfem_get_active_model_info" not in interrupt_on
    assert interrupt_on["dlubal_rfem_update_object"]["allowed_decisions"] == [
        "approve",
        "edit",
        "reject",
    ]
    assert interrupt_on["dlubal_rfem_delete_object"]["allowed_decisions"] == [
        "approve",
        "reject",
    ]
    assert interrupt_on["write_file"] is True


def test_side_effect_prefixes_are_explicit() -> None:
    assert "dlubal_rfem_update_" in SIDE_EFFECT_TOOL_PREFIXES
    assert "dlubal_rfem_delete_" in SIDE_EFFECT_TOOL_PREFIXES
    assert "dlubal_rfem_run_" in SIDE_EFFECT_TOOL_PREFIXES
