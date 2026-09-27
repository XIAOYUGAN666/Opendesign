"""Characterize official Deep Agents skill reload on a checkpointed thread."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from typing import ClassVar

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from app.agent.params.skills.reload import RefreshingSkillsMiddleware


class BoundModel(FakeListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class PausedModel(FakeMessagesListChatModel):
    entered: ClassVar[Event] = Event()
    resume: ClassVar[Event] = Event()
    calls: ClassVar[int] = 0

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        type(self).calls += 1
        if type(self).calls == 1:
            type(self).entered.set()
            assert type(self).resume.wait(timeout=10)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def graph_for(root: Path, *, checkpointer=None, model=None, reload=False):
    backend = CompositeBackend(
        default=StateBackend(),
        routes={"/skills/": FilesystemBackend(root_dir=root, virtual_mode=True)},
    )
    graph = create_deep_agent(
        model=model or BoundModel(responses=["done"]),
        tools=[],
        backend=backend,
        skills=["/skills/"],
        middleware=[RefreshingSkillsMiddleware(backend=backend, sources=["/skills/"])] if reload else [],
        checkpointer=checkpointer or InMemorySaver(),
    )
    return graph, backend


def metadata_names(graph, config):
    return {
        item["name"]
        for item in graph.get_state(config).values.get("skills_metadata", []) or []
    }


def test_same_thread_reloads_skills_on_next_run(tmp_path: Path):
    skill_root = tmp_path / "skills"
    skill_root.mkdir()
    graph, _ = graph_for(skill_root)
    config = {"configurable": {"thread_id": "skill-reload-test"}}

    graph.invoke({"messages": [{"role": "user", "content": "hello"}]}, config)
    assert metadata_names(graph, config) == set()

    package = skill_root / "sample-skill"
    package.mkdir()
    (package / "SKILL.md").write_text(
        "---\nname: sample-skill\ndescription: Sample skill for reload.\n---\n# Sample\n",
        encoding="utf-8",
    )
    graph.invoke({"messages": [{"role": "user", "content": "again"}], "skills_metadata": None}, config)
    assert metadata_names(graph, config) == {"sample-skill"}

    (package / "SKILL.md").unlink()
    package.rmdir()
    graph.invoke({"messages": [{"role": "user", "content": "last"}], "skills_metadata": None}, config)
    assert metadata_names(graph, config) == set()


def test_agent_middleware_can_refresh_checkpointed_skill_index(tmp_path: Path):
    root = tmp_path / "skills"
    root.mkdir()
    checkpointer = InMemorySaver()
    graph, _ = graph_for(root, checkpointer=checkpointer, reload=True)
    config = {"configurable": {"thread_id": "automatic-reload"}}
    graph.invoke({"messages": [{"role": "user", "content": "first"}]}, config)
    assert metadata_names(graph, config) == set()
    package = root / "sample-skill"
    package.mkdir()
    (package / "SKILL.md").write_text("---\nname: sample-skill\ndescription: Sample.\n---\n# Sample\n", encoding="utf-8")
    graph.invoke({"messages": [{"role": "user", "content": "second"}]}, config)
    assert metadata_names(graph, config) == {"sample-skill"}

def test_active_run_keeps_immutable_skill_snapshot(tmp_path: Path):
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    for root, content in ((first_root, "first generation"), (second_root, "second generation")):
        package = root / "sample-skill"
        package.mkdir(parents=True)
        (package / "SKILL.md").write_text(
            f"---\nname: sample-skill\ndescription: {content}.\n---\n# {content}\n",
            encoding="utf-8",
        )
    PausedModel.entered = Event()
    PausedModel.resume = Event()
    PausedModel.calls = 0
    path = "/skills/sample-skill/SKILL.md"
    old_model = PausedModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"file_path": path}, "id": "old-read"}]),
        AIMessage(content="done"),
    ])
    checkpointer = InMemorySaver()
    first_graph, first_backend = graph_for(first_root, checkpointer=checkpointer, model=old_model)
    second_graph, second_backend = graph_for(second_root, checkpointer=checkpointer)
    first_config = {"configurable": {"thread_id": "skill-snapshot-old"}}
    second_config = {"configurable": {"thread_id": "skill-snapshot-new"}}
    with ThreadPoolExecutor(max_workers=1) as pool:
        active = pool.submit(first_graph.invoke, {"messages": [{"role": "user", "content": "first"}]}, first_config)
        assert PausedModel.entered.wait(timeout=10)
        second_graph.invoke({"messages": [{"role": "user", "content": "second"}]}, second_config)
        assert metadata_names(second_graph, second_config) == {"sample-skill"}
        PausedModel.resume.set()
        result = active.result(timeout=10)
    assert metadata_names(first_graph, first_config) == {"sample-skill"}
    assert any(isinstance(message, ToolMessage) and "first generation" in str(message.content)
               for message in result["messages"])
    assert "first generation" in first_backend.read(path).file_data["content"]
    assert "second generation" in second_backend.read(path).file_data["content"]
