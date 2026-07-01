from app.agent.params.interrupt_on import create_interrupt_on
from app.agent.params.interrupt_on.policy import STATIC_INTERRUPT_ON


def test_static_native_tools_require_official_decisions() -> None:
    assert create_interrupt_on() == {
        "write_file": True,
        "edit_file": True,
    }


def test_rfem_interrupt_policy_is_not_static_prefix_based() -> None:
    assert STATIC_INTERRUPT_ON == {
        "write_file": True,
        "edit_file": True,
    }
