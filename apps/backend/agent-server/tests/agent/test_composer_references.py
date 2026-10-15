"""Official directive wire and transient model-request integration."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain.agents.middleware import ModelRequest, ModelResponse
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.runtime import Runtime

from app.agent.params.middleware import factory
from app.agent.plugin_runtime.catalog import PluginToolCatalog


def test_official_formatter_cases_are_understood():
    fixture = json.loads((Path(__file__).parents[1] / "fixtures/composer-directives.json").read_text(encoding="utf-8"))
    for case in fixture["cases"]:
        item = case["item"]
        assert factory._parse_composer_references(case["serialized"]) == [(item["type"], item["id"])]
    assert factory._parse_composer_references(":skill[审查]{name=review} :plugin[Rhino]{name=rhino} :skill[review] :other[x]") == [("skill", "review"), ("plugin", "rhino")]


def test_task_texts_do_not_join_blocks_or_reuse_older_human():
    messages = [HumanMessage(content=":skill[old]"), AIMessage(content="done"), HumanMessage(content=[{"type": "text", "text": ":skill[review"}, {"type": "text", "text": "]"}, {"type": "file", "file_id": ":skill[wrong]"}]), ToolMessage(content=":plugin[wrong]", tool_call_id="test")]
    assert factory._composer_task_texts(messages) == (":skill[review", "]")
    assert all(not factory._parse_composer_references(text) for text in factory._composer_task_texts(messages))
    assert factory._composer_task_texts([AIMessage(content=":skill[old]")]) == ()


def request(text=":skill[untrusted label]{name=review}"):
    return ModelRequest(model=FakeListChatModel(responses=["done"]), messages=[HumanMessage(content=text)], tools=[], runtime=Runtime(), state={"skills_metadata": [{"name": "frontmatter-name", "path": "/skills/review/SKILL.md", "description": "Review"}]}, system_message=SystemMessage(content=[{"type": "text", "text": "base", "cache_control": {"type": "ephemeral"}}]))


async def capture(req, catalog=None):
    handler = AsyncMock(return_value=ModelResponse(result=[AIMessage(content="done")]))
    await factory.create_composer_reference_middleware(plugin_catalog=catalog or PluginToolCatalog()).awrap_model_call(req, handler)
    return handler.call_args.args[0]


@pytest.mark.asyncio
async def test_preserves_system_blocks_messages_tools_and_resolves_trusted_skill_path():
    req = request()
    updated = await capture(req)
    assert updated.system_message.content_blocks[:-1] == req.system_message.content_blocks
    hint = updated.system_message.content_blocks[-1]["text"]
    assert "/skills/review/SKILL.md" in hint
    assert "frontmatter-name" in hint
    assert "untrusted label" not in hint
    assert updated.messages == req.messages and updated.tools == req.tools
    assert "Composer selections" not in str(req.system_message.content)
    assert req.state == {"skills_metadata": [{"name": "frontmatter-name", "path": "/skills/review/SKILL.md", "description": "Review"}]}


@pytest.mark.asyncio
async def test_plain_turn_bypasses_registry_and_does_not_inherit_selection(monkeypatch):
    lookup = AsyncMock(side_effect=AssertionError("must not query"))
    monkeypatch.setattr(factory, "get_plugin_runtime_composition", lookup)
    req = request("hello")
    req.messages.insert(0, HumanMessage(content=":plugin[rhino]"))
    assert await capture(req) is req


@pytest.mark.asyncio
@pytest.mark.parametrize("text", [":skill[missing]", ":skill[escape]{name=../../private}"])
async def test_missing_skill_has_safe_actionable_error(text):
    with pytest.raises(ValueError, match="重新选择") as error:
        await capture(request(text))
    assert "private" not in str(error.value)


@pytest.mark.asyncio
async def test_plugin_source_qualified_id_resolves_exact_trusted_path_without_native_fallback():
    source = "plugin-0123456789abcdef"
    req = request(f":skill[Review]{{name={source}--review}}")
    req.state["skills_metadata"].append({"name": "review", "description": "Plugin review",
        "path": f"/skills/.plugin-sources/{source}/review/SKILL.md"})
    hint = (await capture(req)).system_message.content_blocks[-1]["text"]
    assert f"/skills/.plugin-sources/{source}/review/SKILL.md" in hint
    imported = request(":skill[Review]{name=review}")
    imported = imported.override(state={"skills_metadata": list(req.state["skills_metadata"])})
    assert "Read /skills/review/SKILL.md" in (await capture(imported)).system_message.content_blocks[-1]["text"]
    imported.state["skills_metadata"] = imported.state["skills_metadata"][1:]
    with pytest.raises(ValueError, match="重新选择"):
        await capture(imported)


@pytest.mark.asyncio
async def test_duplicate_trusted_skill_identity_is_rejected():
    req = request()
    req.state["skills_metadata"].append(dict(req.state["skills_metadata"][0]))
    with pytest.raises(ValueError, match="重新选择"):
        await capture(req)


@pytest.mark.asyncio
async def test_imported_nested_metadata_cannot_impersonate_plugin_source():
    source = "plugin-0123456789abcdef"
    req = request(f":skill[Spoof]{{name={source}--review}}")
    req = req.override(state={"skills_metadata": [{"name": "review", "description": "Nested imported resource",
        "path": f"/skills/{source}/review/SKILL.md"}]})
    with pytest.raises(ValueError, match="重新选择"):
        await capture(req)


@pytest.mark.asyncio
async def test_stale_generation_is_not_substituted(monkeypatch):
    eligible = AsyncMock(return_value=[SimpleNamespace(packageId="rhino", connectorInstanceId="current", generation=2)])
    monkeypatch.setattr(factory, "get_plugin_runtime_composition", lambda: SimpleNamespace(registry=SimpleNamespace(eligible=eligible)))
    catalog = PluginToolCatalog({"read_status": SimpleNamespace(connector_instance_id="current", generation=1, approval_preference="ask", adapter_tool_name="read_status")})
    with pytest.raises(ValueError, match="重新选择"):
        await capture(request(":plugin[rhino]"), catalog)


@pytest.mark.asyncio
async def test_plugin_preference_preserves_other_authorized_tools(monkeypatch):
    eligible = AsyncMock(return_value=[SimpleNamespace(packageId="rhino", connectorInstanceId="current", generation=2)])
    monkeypatch.setattr(factory, "get_plugin_runtime_composition", lambda: SimpleNamespace(registry=SimpleNamespace(eligible=eligible)))
    catalog = PluginToolCatalog({"read_status": SimpleNamespace(connector_instance_id="current", generation=2, approval_preference="ask", adapter_tool_name="read_status", plugin_identity=SimpleNamespace(packageId="rhino"))})
    req = request(":plugin[malicious label]{name=rhino}")
    req = req.override(tools=[{"name": "read_status"}, {"name": "other_authorized"}])
    updated = await capture(req, catalog)
    assert updated.tools == req.tools
    assert "read_status" in updated.system_message.content_blocks[-1]["text"]
    assert "malicious" not in updated.system_message.content_blocks[-1]["text"]


@pytest.mark.asyncio
async def test_composer_reference_survives_disable_in_old_scope(monkeypatch):
    lookup = AsyncMock(side_effect=AssertionError("frozen catalog must own composer membership"))
    monkeypatch.setattr(factory, "get_plugin_runtime_composition", lookup)
    catalog = PluginToolCatalog({"rhino__inspect": SimpleNamespace(
        connector_instance_id="retained", generation=1, approval_preference="ask",
        adapter_tool_name="rhino__inspect", plugin_identity=SimpleNamespace(packageId="rhino"))})
    req = request(":plugin[Rhino]{name=rhino}").override(tools=[{"name": "rhino__inspect"}])
    assert "rhino__inspect" in (await capture(req, catalog)).system_message.content_blocks[-1]["text"]


@pytest.mark.asyncio
async def test_official_skill_read_and_checkpoint_new_turn(tmp_path):
    from deepagents import create_deep_agent
    from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
    from langchain.agents.middleware import wrap_model_call
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langgraph.checkpoint.memory import InMemorySaver

    class BoundModel(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    package = tmp_path / "review"
    package.mkdir()
    (package / "SKILL.md").write_text("---\nname: review\ndescription: Review the task.\n---\nSKILL_BODY_MARKER\n", encoding="utf-8")
    captured = []

    @wrap_model_call
    async def observe(req, handler):
        captured.append(req)
        return await handler(req)

    graph = create_deep_agent(
        model=BoundModel(responses=[AIMessage(content="", tool_calls=[{"id": "read-selected", "name": "read_file", "args": {"file_path": "/skills/review/SKILL.md"}}]), AIMessage(content="done"), AIMessage(content="plain")]),
        backend=CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(root_dir=tmp_path, virtual_mode=True)}),
        skills=["/skills/"],
        middleware=[factory.create_composer_reference_middleware(plugin_catalog=PluginToolCatalog()), observe],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "composer-skill"}}
    result = await graph.ainvoke({"messages": [HumanMessage(id="task", content=":skill[review]")]}, config)
    assert any(isinstance(message, ToolMessage) and "SKILL_BODY_MARKER" in str(message.content) for message in result["messages"])
    assert "SKILL_BODY_MARKER" not in str(captured[0].system_message.content)
    assert all("Composer selections" in str(req.system_message.content) for req in captured)
    assert all(not isinstance(message, SystemMessage) for message in result["messages"])
    await graph.ainvoke({"messages": [HumanMessage(content="hello")]}, config)
    assert "Composer selections" not in str(captured[-1].system_message.content)
    # Official message ID replacement resolves the new task content.
    await graph.ainvoke({"messages": [HumanMessage(id="edit-task", content=":skill[review]")]}, config)
    await graph.ainvoke({"messages": [HumanMessage(id="edit-task", content="edited plain task")]}, config)
    assert "Composer selections" not in str(captured[-1].system_message.content)


def test_compacted_source_is_not_invented():
    assert factory._composer_task_texts([AIMessage(content="Summary: :skill[review]")]) == ()


@pytest.mark.asyncio
async def test_official_interrupt_resume_retains_source_task():
    from deepagents import create_deep_agent
    from langchain.agents.middleware import wrap_model_call
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command, interrupt

    class BoundModel(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    @tool
    def request_approval() -> str:
        """Pause a deterministic test for approval."""
        return str(interrupt("approve"))

    seen = []

    @wrap_model_call
    async def observe(req, handler):
        seen.append(factory._composer_task_texts(req.messages))
        return await handler(req)

    graph = create_deep_agent(model=BoundModel(responses=[AIMessage(content="", tool_calls=[{"name": "request_approval", "id": "approval", "args": {}}]), AIMessage(content="done")]), tools=[request_approval], middleware=[observe], checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "reference-resume"}}
    result = await graph.ainvoke({"messages": [HumanMessage(content=":plugin[rhino]")]}, config)
    assert result["__interrupt__"]
    await graph.ainvoke(Command(resume="approved"), config)
    assert seen == [(":plugin[rhino]",), (":plugin[rhino]",)]
