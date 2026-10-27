import base64
import hashlib
import json

import pytest

from app.agent.params.skills.registry import SkillHostSnapshotV1, SkillRuntimeError, SkillRuntimeRegistry


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def package_skill(package: str, text: str) -> dict:
    content = f"---\nname: shared\ndescription: Test\n---\n{text}\n".encode()
    inventory = [{"relativePath": "SKILL.md", "sha256": digest(content), "sizeBytes": len(content)}]
    content_digest = digest(json.dumps(inventory, separators=(",", ":")).encode())
    source_id = "package-" + hashlib.sha256(("local\0" + package).encode()).hexdigest()[:16]
    return {
        "id": source_id + "--shared", "digest": content_digest, "source": "package", "trusted": True,
        "sourceIdentity": {"kind": "package", "sourceId": source_id, "skillId": "shared",
                           "packageIdentity": {"kind": "local", "packageId": package},
                           "contentDigest": content_digest},
        "files": [{"relativePath": "SKILL.md", "digest": digest(content),
                   "contentBase64": base64.b64encode(content).decode()}],
    }


def test_package_scoped_skills_do_not_collide_and_freeze_exact_content(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path)
    first = package_skill("local-a", "first")
    second = package_skill("local-b", "second")
    registry.publish(SkillHostSnapshotV1.model_validate({
        "schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [first, second],
    }))
    sources = registry.plugin_sources([])
    assert len(sources) == 2
    frozen = registry.make_run_snapshot(sources)
    try:
        assert len(frozen.discovery_sources) == 3
        for entry in (first, second):
            relative = f".plugin-sources/{entry['sourceIdentity']['sourceId']}/shared/SKILL.md"
            assert (frozen.root / relative).is_file()
        replacement = package_skill("local-a", "changed")
        registry.publish(SkillHostSnapshotV1.model_validate({
            "schemaVersion": 1, "hostGeneration": "host-1", "revision": 2, "skills": [replacement, second],
        }))
        assert b"first" in (frozen.root / f".plugin-sources/{first['sourceIdentity']['sourceId']}/shared/SKILL.md").read_bytes()
        with pytest.raises(SkillRuntimeError, match="sourceUnavailable"):
            registry.make_run_snapshot(sources)
    finally:
        frozen.close()


def test_package_identity_and_trust_cannot_be_forged(tmp_path):
    entry = package_skill("local-a", "first")
    entry["sourceIdentity"]["sourceId"] = "package-" + "0" * 16
    with pytest.raises(ValueError):
        SkillHostSnapshotV1.model_validate({"schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [entry]})
    entry = package_skill("local-a", "first")
    entry["trusted"] = False
    with pytest.raises(ValueError):
        SkillHostSnapshotV1.model_validate({"schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [entry]})


def test_official_package_identity_accepts_host_domain_ids():
    entry = package_skill("official.team_plugin", "first")
    origin = entry["sourceIdentity"]
    origin["packageIdentity"]["kind"] = "official"
    origin["sourceId"] = "package-" + hashlib.sha256(b"official\0official.team_plugin").hexdigest()[:16]
    entry["id"] = origin["sourceId"] + "--shared"
    SkillHostSnapshotV1.model_validate({"schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [entry]})
    origin["packageIdentity"]["packageId"] = "invalid..name"
    with pytest.raises(ValueError):
        SkillHostSnapshotV1.model_validate({"schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [entry]})


def test_standalone_legacy_skill_source_is_rejected():
    entry = package_skill("local-a", "first")
    entry.update(id="shared", source="local", sourceIdentity=None)
    with pytest.raises(ValueError):
        SkillHostSnapshotV1.model_validate({"schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [entry]})


@pytest.mark.asyncio
async def test_package_skill_reference_uses_its_scoped_identity(tmp_path):
    from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
    from langgraph.runtime import Runtime
    from app.agent.params.skills.reload import RefreshingSkillsMiddleware
    from tests.agent.test_composer_references import request, capture

    registry = SkillRuntimeRegistry(tmp_path)
    first = package_skill("local-a", "first")
    second = package_skill("local-b", "second")
    registry.publish(SkillHostSnapshotV1.model_validate({
        "schemaVersion": 1, "hostGeneration": "host-1", "revision": 1, "skills": [first, second],
    }))
    frozen = registry.make_run_snapshot(registry.plugin_sources([]))
    try:
        backend = CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(root_dir=frozen.root, virtual_mode=True)})
        state = await RefreshingSkillsMiddleware(backend=backend, sources=frozen.discovery_sources).abefore_agent({}, Runtime(), {})
        req = request(f":skill[Shared]{{name={first['id']}}}").override(state=state)
        result = await capture(req)
        assert first["sourceIdentity"]["sourceId"] in str(result)
        with pytest.raises(ValueError, match="重新选择"):
            await capture(request(":skill[Shared]{name=shared}").override(state=state))
    finally:
        frozen.close()
