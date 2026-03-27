import pytest

from app.runtime.graph_registry import REGISTRY


def test_registry_has_required_graphs():
    graphs = REGISTRY.list_graphs()
    assert "design" in graphs
    assert "qa" in graphs


def test_registry_raises_for_unknown_graph():
    with pytest.raises(KeyError):
        REGISTRY.get_graph("missing_graph")


def test_registry_compiles_graph_once_per_id():
    graph_a = REGISTRY.get_graph("design")
    graph_b = REGISTRY.get_graph("design")
    assert graph_a is graph_b
