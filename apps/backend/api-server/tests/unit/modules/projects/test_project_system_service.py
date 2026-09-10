from __future__ import annotations

from src.modules.projects.service import system_project_display_name


def test_legacy_system_project_name_is_disambiguated_only_for_a_name_collision() -> None:
    assert system_project_display_name("OpenDesign", "legacy-default", set()) == "OpenDesign"
    assert (
        system_project_display_name("OpenDesign", "legacy-default", {"OpenDesign"})
        == "OpenDesign（默认）"
    )
    assert system_project_display_name("OpenDesign", None, {"OpenDesign"}) == "OpenDesign"
