from app.agent.governance.capability_detection import detect_required_capabilities


def test_current_lookup_requires_web_search() -> None:
    assert detect_required_capabilities("current_lookup") == ["web_search"]


def test_status_query_requires_system_status() -> None:
    assert detect_required_capabilities("status_query") == ["system_status"]
