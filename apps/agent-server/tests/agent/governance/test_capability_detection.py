from app.agent.governance.capability_detection import detect_required_capabilities


def test_current_lookup_requires_web_search() -> None:
    assert detect_required_capabilities("current_lookup")[0].model_dump() == {
        "domain": "web",
        "actions": ["search"],
        "preferredCapabilityIds": ["web_search"],
    }


def test_status_query_requires_system_status() -> None:
    assert detect_required_capabilities("status_query")[0].model_dump() == {
        "domain": "system",
        "actions": ["read"],
        "preferredCapabilityIds": ["system_status"],
    }


def test_software_write_requires_engineering_create_update_actions() -> None:
    assert detect_required_capabilities("software_write")[0].model_dump() == {
        "domain": "engineering_software",
        "actions": ["create", "update"],
        "preferredCapabilityIds": [],
    }


def test_rfem_software_write_requires_create_and_read_actions() -> None:
    assert detect_required_capabilities(
        "software_write",
        normalized_intent={"targetSystem": "rfem", "targetObject": "steel_i_beam"},
    )[0].model_dump() == {
        "domain": "engineering_software",
        "actions": ["read", "create"],
        "preferredCapabilityIds": ["rfem_modeling"],
    }
