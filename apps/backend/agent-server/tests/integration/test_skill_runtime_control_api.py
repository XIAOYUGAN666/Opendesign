import base64
import hashlib
import json

import httpx
import pytest
from starlette.applications import Starlette

from app.agent.params.skills.registry import SkillHostSnapshotV1, SkillRuntimeRegistry
from app.control_api.skill_runtime import routes


def digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def snapshot(*, source: str = "bundled", trusted: bool = True, revision: int = 1) -> dict:
    content = b"---\nname: sample-skill\ndescription: Sample skill.\n---\n# Sample\n"
    inventory = [{"relativePath": "SKILL.md", "sha256": digest(content), "sizeBytes": len(content)}]
    total_digest = digest(json.dumps(inventory, separators=(",", ":")).encode("utf-8"))
    return {
        "schemaVersion": 1,
        "hostGeneration": "host-generation-1",
        "revision": revision,
        "skills": [{
            "id": "sample-skill", "digest": total_digest, "source": source,
            "trusted": trusted,
            "files": [{"relativePath": "SKILL.md", "digest": digest(content),
                       "contentBase64": base64.b64encode(content).decode("ascii")}],
        }],
    }


def test_host_snapshot_accepts_crlf_skill_file(tmp_path):
    value = snapshot()
    content = base64.b64decode(value["skills"][0]["files"][0]["contentBase64"]).replace(b"\n", b"\r\n")
    value["skills"][0]["files"][0]["contentBase64"] = base64.b64encode(content).decode("ascii")
    value["skills"][0]["files"][0]["digest"] = digest(content)
    inventory = [{"relativePath": "SKILL.md", "sha256": digest(content), "sizeBytes": len(content)}]
    value["skills"][0]["digest"] = digest(json.dumps(inventory, separators=(",", ":")).encode("utf-8"))
    registry = SkillRuntimeRegistry(tmp_path)
    assert registry.publish(SkillHostSnapshotV1.model_validate(value))["skills"][0]["synced"]


@pytest.fixture
def application(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8199")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-test")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-test")
    app = Starlette(routes=routes)
    app.state.skill_runtime = SkillRuntimeRegistry(tmp_path)
    return app


@pytest.mark.asyncio
async def test_host_snapshot_rejects_invalid_generation_or_digest(application):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        good = snapshot()
        assert (await client.put("/skill-runtime/host-snapshot", json=good,
            headers={"authorization": "Bearer ui-test"})).status_code == 403
        bad = snapshot()
        bad["skills"][0]["files"][0]["digest"] = "sha256:" + "0" * 64
        assert (await client.put("/skill-runtime/host-snapshot", json=bad,
            headers={"authorization": "Bearer runtime-test"})).status_code == 409
        assert (await client.put("/skill-runtime/host-snapshot", json=good,
            headers={"authorization": "Bearer runtime-test"})).status_code == 200
        assert (await client.put("/skill-runtime/host-snapshot", json=good,
            headers={"authorization": "Bearer runtime-test"})).status_code == 200
        stale = snapshot(revision=0)
        assert (await client.put("/skill-runtime/host-snapshot", json=stale,
            headers={"authorization": "Bearer runtime-test"})).status_code == 409
        assert (await client.get("/skill-runtime/status?token=x",
            headers={"authorization": "Bearer ui-test"})).status_code == 400


@pytest.mark.asyncio
async def test_local_activation_requires_digest_trust(application, tmp_path):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        headers = {"authorization": "Bearer runtime-test"}
        await client.put("/skill-runtime/host-snapshot", json=snapshot(source="local", trusted=False), headers=headers)
        activate = {"expectedRevision": 0, "enabled": True}
        url = "/skill-runtime/skills/sample-skill/activation"
        denied = await client.put(url, json=activate, headers={"authorization": "Bearer ui-test"})
        assert denied.status_code == 409 and denied.json()["error"]["category"] == "trustRequired"
        await client.put("/skill-runtime/host-snapshot", json=snapshot(source="local", revision=2), headers=headers)
        status = await client.get("/skill-runtime/status", headers={"authorization": "Bearer ui-test"})
        assert status.json()["skills"][0]["enabled"] is False
        enabled = await client.put(url, json=activate, headers={"authorization": "Bearer ui-test"})
        assert enabled.status_code == 200 and enabled.json()["skills"][0]["enabled"] is True
        assert (await client.put(url, json=activate, headers={"authorization": "Bearer ui-test"})).status_code == 409
        restarted = SkillRuntimeRegistry(tmp_path)
        assert restarted.status()["skills"] == []


@pytest.mark.asyncio
async def test_skill_snapshot_rejects_raw_path_and_oversized_body(application):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199",
        headers={"authorization": "Bearer runtime-test"}) as client:
        invalid = snapshot()
        invalid["skills"][0]["files"][0]["relativePath"] = "../private"
        assert (await client.put("/skill-runtime/host-snapshot", json=invalid)).status_code == 422
        assert (await client.put("/skill-runtime/host-snapshot", content=b"x" * (12 * 1024 * 1024 + 1))).status_code == 413
