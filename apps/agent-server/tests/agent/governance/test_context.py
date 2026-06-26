from app.agent.governance.context import normalize_runtime_context


def test_normalize_runtime_context_injects_current_date() -> None:
    context = normalize_runtime_context({"modelName": "dynamic"})

    assert context.modelName == "dynamic"
    assert context.timezone == "Asia/Shanghai"
    assert context.locale == "zh-CN"
    assert context.currentDate


def test_runtime_context_preserves_approval_mode_snapshot() -> None:
    context = normalize_runtime_context(
        {
            "modelName": "dynamic",
            "currentDate": "2026-06-26",
            "approvalModeSnapshot": "full_access",
        }
    )

    assert context.approvalModeSnapshot == "full_access"
