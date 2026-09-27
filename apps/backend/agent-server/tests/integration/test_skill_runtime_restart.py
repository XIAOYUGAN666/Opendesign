from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.skills.registry import SkillHostSnapshotV1, SkillRuntimeRegistry
from tests.agent.test_skill_run_reload import graph_for, metadata_names
from tests.integration.test_skill_runtime_control_api import snapshot


def test_ignored_source_skill_requires_install_and_activation_on_existing_thread(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path / "registry")
    checkpointer = InMemorySaver()
    config = {"configurable": {"thread_id": "existing-thread"}}

    initial = registry.make_run_snapshot()
    graph, _ = graph_for(initial.root, checkpointer=checkpointer, reload=True)
    graph.invoke({"messages": [{"role": "user", "content": "before install"}]}, config)
    assert metadata_names(graph, config) == set()
    initial.close()

    registry.publish(SkillHostSnapshotV1.model_validate(snapshot()))
    installed_only = registry.make_run_snapshot()
    graph, _ = graph_for(installed_only.root, checkpointer=checkpointer, reload=True)
    graph.invoke({"messages": [{"role": "user", "content": "installed only"}]}, config)
    assert metadata_names(graph, config) == set()
    installed_only.close()

    registry.activate("sample-skill", 0, True)
    enabled = registry.make_run_snapshot()
    graph, backend = graph_for(enabled.root, checkpointer=checkpointer, reload=True)
    graph.invoke({"messages": [{"role": "user", "content": "enabled"}]}, config)
    assert metadata_names(graph, config) == {"sample-skill"}
    assert "# Sample" in backend.read("/skills/sample-skill/SKILL.md").file_data["content"]

    registry.activate("sample-skill", 1, False)
    assert enabled.root.joinpath("sample-skill/SKILL.md").is_file()
    disabled = registry.make_run_snapshot()
    graph, _ = graph_for(disabled.root, checkpointer=checkpointer, reload=True)
    graph.invoke({"messages": [{"role": "user", "content": "disabled"}]}, config)
    assert metadata_names(graph, config) == set()
    enabled.close()
    disabled.close()


def test_restart_fails_closed_until_current_host_snapshot_arrives(tmp_path):
    root = tmp_path / "registry"
    registry = SkillRuntimeRegistry(root)
    registry.publish(SkillHostSnapshotV1.model_validate(snapshot()))
    registry.activate("sample-skill", 0, True)
    restarted = SkillRuntimeRegistry(root)
    assert restarted.status()["skills"] == []
    empty = restarted.make_run_snapshot()
    assert not list(empty.root.iterdir())
    empty.close()
    restarted.publish(SkillHostSnapshotV1.model_validate(snapshot(revision=2)))
    assert restarted.status()["skills"][0]["enabled"] is True
    restarted.publish(SkillHostSnapshotV1.model_validate({
        "schemaVersion": 1, "hostGeneration": "host-generation-1", "revision": 3, "skills": [],
    }))
    assert SkillRuntimeRegistry(root).status()["revision"] == 2
