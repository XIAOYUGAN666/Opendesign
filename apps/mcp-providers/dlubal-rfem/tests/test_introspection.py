from __future__ import annotations

import importlib
import warnings
from types import SimpleNamespace

import pytest
from google.protobuf.descriptor import FieldDescriptor

from dlubal_rfem_mcp.introspection.index import (
    Index,
    field_type,
    get_index,
    reset_index_cache_for_tests,
)
from dlubal_rfem_mcp.introspection.render import render_search
from dlubal_rfem_mcp.introspection.resolve import apply_output_budget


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


def populated_fake_index() -> Index:
    index = Index()
    index.objects["fake"] = []
    return index


def test_field_type_uses_non_deprecated_repeated_api() -> None:
    field = SimpleNamespace(
        enum_type=None,
        message_type=None,
        type=FieldDescriptor.TYPE_INT32,
        is_repeated=True,
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert field_type(field) == "list[int]"


def test_index_failure_is_not_cached() -> None:
    reset_index_cache_for_tests()
    calls = 0

    def builder() -> Index:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ImportError("temporary")
        return populated_fake_index()

    first = get_index(version_provider=lambda: "2.14.13", builder=builder)
    second = get_index(version_provider=lambda: "2.14.13", builder=builder)

    assert first.error is not None
    assert second.error is None
    assert calls == 2


def test_index_cache_is_scoped_by_dlubal_api_version() -> None:
    reset_index_cache_for_tests()
    calls: list[str] = []

    get_index(
        version_provider=lambda: "2.14.13",
        builder=lambda: (calls.append("a") or populated_fake_index()),
    )
    get_index(
        version_provider=lambda: "2.15.0",
        builder=lambda: (calls.append("b") or populated_fake_index()),
    )

    assert calls == ["a", "b"]


def test_introspection_output_has_stable_32768_character_budget() -> None:
    result = apply_output_budget("x" * 40_000)

    assert len(result) <= 32_768
    assert "refine" in result.lower() or "drill" in result.lower()


def test_search_ties_have_stable_display_kind_and_drilldown_order() -> None:
    index = Index()
    index.search = [
        ("beam", "Zeta", "object", "zeta"),
        ("beam", "alpha", "object", "alpha"),
        ("beam", "Alpha", "field", "field_alpha"),
    ]

    first = render_search(index, ["beam"])
    second = render_search(index, ["beam"])

    assert first == second
    assert first.index("alpha") < first.index("Zeta")
