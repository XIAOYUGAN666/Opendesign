from types import SimpleNamespace
from app.agent.params.middleware.run_activity import RunActivityMiddleware


def test_mcp_display_freezes_native_identity_without_alias_guessing():
    entry = SimpleNamespace(
        native_tool_name="search_docs",
        plugin_identity=SimpleNamespace(
            packageId="docs", sourceIdentity="official-market"
        ),
        metadata={
            "mcp": {
                "tool": {
                    "title": "Search documentation",
                    "annotations": {"title": "Secondary"},
                }
            }
        },
    )
    middleware = RunActivityMiddleware(effective_run_context=None)
    assert hasattr(middleware, "tool_displays")
    middleware.plugin_catalog = SimpleNamespace(
        tools_by_adapter_name={"hashed_alias": entry}
    )
    values = middleware.tool_displays([{"id": "call-a", "name": "hashed_alias"}])
    assert len(values) == 1
    wire = values[0].model_dump(by_alias=True)
    assert wire["title"] == "Search documentation"
    assert wire["nativeToolName"] == "search_docs"
    assert wire["toolCallId"] == "call-a"
    assert (
        middleware.tool_displays([{"id": "call-b", "name": "docs__search_docs"}]) == ()
    )


def test_display_title_falls_back_to_annotation_then_native_name():
    entry = SimpleNamespace(
        native_tool_name="native",
        plugin_identity=SimpleNamespace(
            packageId="docs", sourceIdentity="official-market"
        ),
        metadata={"mcp": {"tool": {"annotations": {"title": "Annotated"}}}},
    )
    middleware = RunActivityMiddleware(effective_run_context=None)
    assert hasattr(middleware, "tool_displays")
    middleware.plugin_catalog = SimpleNamespace(tools_by_adapter_name={"alias": entry})
    assert (
        middleware.tool_displays([{"id": "a", "name": "alias"}])[0].title == "Annotated"
    )
    entry.metadata = {}
    assert middleware.tool_displays([{"id": "a", "name": "alias"}])[0].title == "native"


def test_invalid_optional_display_identity_does_not_break_a_source_response():
    entry = SimpleNamespace(
        native_tool_name="native",
        plugin_identity=SimpleNamespace(
            packageId="docs", sourceIdentity="official-market"
        ),
        metadata={},
    )
    middleware = RunActivityMiddleware(
        effective_run_context=None,
        plugin_catalog=SimpleNamespace(tools_by_adapter_name={"alias": entry}),
    )
    assert middleware.tool_displays([{"id": None, "name": "alias"}]) == ()
    assert middleware.tool_displays([{"id": "x" * 513, "name": "alias"}]) == ()
