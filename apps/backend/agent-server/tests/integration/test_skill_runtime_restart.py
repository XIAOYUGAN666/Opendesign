from app.agent.params.skills.registry import SkillHostSnapshotV1, SkillRuntimeRegistry
from tests.integration.test_skill_runtime_control_api import snapshot


def test_package_disable_keeps_existing_run_frozen(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path / "registry")
    value = snapshot()
    registry.publish(SkillHostSnapshotV1.model_validate(value))
    frozen = registry.make_run_snapshot(registry.plugin_sources([]))
    source = value["skills"][0]["sourceIdentity"]["sourceId"]
    content = frozen.root / ".plugin-sources" / source / "sample-skill" / "SKILL.md"
    try:
        assert content.is_file()
        registry.publish(SkillHostSnapshotV1.model_validate({**value, "revision": 2, "skills": []}))
        latest = registry.make_run_snapshot(registry.plugin_sources([]))
        try:
            assert content.is_file()
            assert not (latest.root / ".plugin-sources" / source).exists()
        finally:
            latest.close()
    finally:
        frozen.close()


def test_restart_requires_current_host_snapshot(tmp_path):
    root = tmp_path / "registry"
    root.mkdir()
    (root / "activation.v1.json").write_text("invalid legacy bytes", encoding="utf-8")
    registry = SkillRuntimeRegistry(root)
    registry.publish(SkillHostSnapshotV1.model_validate(snapshot()))
    restarted = SkillRuntimeRegistry(root)
    assert restarted.status()["skills"] == []
    restarted.publish(SkillHostSnapshotV1.model_validate(snapshot(revision=2)))
    assert restarted.status()["skills"][0]["enabled"] is True
