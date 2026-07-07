from __future__ import annotations

import importlib

import pytest


def load_inspector():
    module = importlib.import_module("dlubal_rfem_mcp.introspection")
    index_module = importlib.import_module("dlubal_rfem_mcp.introspection.index")
    idx = index_module.get_index()
    if idx.error is not None or not idx.objects:
        pytest.skip(f"dlubal.api.rfem not available: {idx.error}")
    return module.inspect_rfem_api


def test_introspection_module_exists() -> None:
    assert callable(load_inspector())


def test_object_lookup_lists_fields() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("LoadCase")
    assert "LoadCase" in out
    assert "action_category" in out


def test_object_lookup_is_filterable() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("LoadCase self_weight")
    assert "self_weight" in out
    assert out.count("\n") < inspect_rfem_api("LoadCase").count("\n") + 1


def test_enum_filter_returns_exact_value_not_all() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("ActionCategory office")
    assert "OFFICE" in out.upper()
    assert "of " in out


def test_stress_addon_trap_resolves_to_correct_field() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("stress")
    assert "stress_strain_analysis_active" in out


def test_concrete_addon_keyword_search() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("concrete addon")
    assert "concrete_design_active" in out


def test_relation_annotation_is_present() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("Member line")
    assert "(ref -> Line)" in out


def test_qualified_enum_path_lookup() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("rfem.loading.LoadCase.ActionCategory office")
    assert "rfem.loading.LoadCase.ActionCategory" in out
    assert "OFFICE" in out.upper()


def test_app_method_signature_lookup() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("set_base_data")
    assert "set_base_data" in out
    assert "base_data" in out
    assert "*" in out


def test_delete_object_signature_is_obj_not_kwargs() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("delete_object")
    assert "delete_object(obj" in out


def test_common_shared_types_are_indexed() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("CoordinateSystemRepresentation")
    assert "common.CoordinateSystemRepresentation" in out
    assert "CoordinateSystemType" in out
    assert "common.Vector3d" in inspect_rfem_api("Vector3d")


def test_coordinate_system_local_enum_value() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("CoordinateSystemType local")
    assert "COORDINATE_SYSTEM_TYPE_LOCAL" in out


def test_tree_table_helper_functions_are_indexed() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("get_value_by_path")
    assert "common.tree_table.get_value_by_path" in out
    assert "path" in out


def test_tree_table_helpers_findable_by_topic() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("tree table")
    assert "get_value_by_path" in out or "get_values_by_key" in out


def test_unknown_query_is_helpful_not_empty() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("definitely_not_a_real_rfem_thing_xyz")
    assert "No RFEM API match" in out


def test_empty_query_shows_usage() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("")
    assert "inspect_rfem_api" in out
