from contextlib import asynccontextmanager
from types import SimpleNamespace
import asyncio

import httpx
import pytest
from starlette.applications import Starlette

from app.control_api import plugin_runtime as api
from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.preferences import PluginPreferences, PublicPluginPreferenceStoreAdapter
from tests.agent.test_plugin_preferences import Store


@pytest.mark.asyncio
@pytest.mark.parametrize("lost_method", ["POST", "PUT"])
async def test_lost_uninstall_completion_reply_is_retryable_at_http_boundary(
    application, lost_method,
):
    """Production ASGI routes/JSON/auth; no socket, Provider or engineering calls."""
    from uuid import uuid4

    from tests.agent.test_plugin_contract_schema import publication, snapshot

    class LostCompletionReply(httpx.ASGITransport):
        lost = False

        async def handle_async_request(self, request):
            response = await super().handle_async_request(request)
            if (
                request.method == lost_method
                and request.url.path.endswith("/maintenance")
                and response.status_code == 200
                and not self.lost
            ):
                self.lost = True
                await response.aread()
                await response.aclose()
                raise httpx.ReadError("lost already-committed control reply")
            return response

    payload = snapshot()
    resource = payload["installations"][0]["resource"]
    payload.update(connectors=[], executionObservations=[])
    payload["installations"][0]["generation"] = 0
    path = "/plugin-runtime/packages/dlubal-rfem/maintenance"
    request = {
        "operationId": str(uuid4()),
        "resource": resource,
        "expectedRevision": 1,
        "action": "uninstall",
    }
    async with httpx.AsyncClient(
        transport=LostCompletionReply(application),
        base_url="http://127.0.0.1:8199",
        headers={"authorization": "Bearer runtime-test"},
    ) as client:
        assert (
            await client.put(
                "/plugin-runtime/installations/dlubal-rfem", json=publication()
            )
        ).status_code == 200
        assert (
            await client.put("/plugin-runtime/host-snapshot", json=payload)
        ).status_code == 200
        if lost_method == "POST":
            with pytest.raises(httpx.ReadError, match="already-committed"):
                await client.post(path, json=request)
        assert (await client.post(path, json=request)).json()["status"] == "granted"
        payload.update(revision=2, installations=[])
        assert (
            await client.put("/plugin-runtime/host-snapshot", json=payload)
        ).status_code == 200
        completion = {**request, "observed": "completed"}
        if lost_method == "PUT":
            with pytest.raises(httpx.ReadError, match="already-committed"):
                await client.put(path, json=completion)
        else:
            await client.put(path, json=completion)
        retry = await client.put(path, json=completion)
        assert retry.status_code == 200
        assert retry.json() == {
            "operationId": request["operationId"],
            "resource": resource,
            "revision": 1,
            "status": "granted",
            "threadIds": [],
        }
        denied = await client.put(
            path, json=completion, headers={"authorization": "Bearer ui-test"}
        )
        assert denied.status_code == 403
        changed = await client.put(path, json={**completion, "observed": "compensated"})
        assert changed.status_code == 409
        assert (await client.post(path, json=request)).status_code == 409
        status = await client.get("/plugin-runtime/status")
        assert status.status_code == 200 and status.json()["revision"] == 2


@pytest.mark.asyncio
async def test_offline_preview_configurable_without_connector(application, monkeypatch):
    from tests.agent.test_plugin_contract_schema import publication

    prefs = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )

    @asynccontextmanager
    async def public_store():
        yield prefs

    monkeypatch.setattr(api, "public_preferences", public_store)
    value = publication()
    value["configuration"]["secretSlots"][0].update(
        configured=False, status="missingSecret"
    )
    package = "/plugin-runtime/packages/dlubal-rfem"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199"
    ) as client:
        published = await client.put(
            "/plugin-runtime/installations/dlubal-rfem",
            json=value,
            headers={"authorization": "Bearer runtime-test"},
        )
        assert published.status_code == 200
        tools = await client.get(
            package + "/tools", headers={"authorization": "Bearer ui-test"}
        )
        assert tools.status_code == 200
        assert tools.json()["tools"][0]["name"] == value["tools"][0]["name"]
        initial = await client.get(
            package + "/tool-preferences", headers={"authorization": "Bearer ui-test"}
        )
        assert initial.status_code == 200
        update = {
            "identity": value["identity"],
            "expectedRevision": 1,
            "tools": [
                {
                    "nativeToolName": value["tools"][0]["name"],
                    "semanticFingerprint": initial.json()["tools"][0]["semanticFingerprint"],
                    "permission": "disabled",
                }
            ],
        }
        saved = await client.put(
            package + "/tool-preferences",
            json=update,
            headers={"authorization": "Bearer ui-test"},
        )
        assert saved.status_code == 200 and saved.json()["revision"] == 2
        assert saved.json()["tools"][0]["permission"] == "disabled"
        status = await client.get(
            "/plugin-runtime/connectors", headers={"authorization": "Bearer ui-test"}
        )
        assert status.json()["connectors"] == []


@pytest.mark.parametrize(
    "method,path,token",
    [
        ("PUT", "/plugin-runtime/installations/dlubal-rfem", "ui-test"),
        ("GET", "/plugin-runtime/packages/dlubal-rfem/tools", "runtime-test"),
        (
            "GET",
            "/plugin-runtime/packages/dlubal-rfem/tool-preferences",
            "runtime-test",
        ),
        (
            "PUT",
            "/plugin-runtime/packages/dlubal-rfem/tool-preferences",
            "runtime-test",
        ),
    ],
)
@pytest.mark.asyncio
async def test_publication_and_preferences_role_negatives(
    application, method, path, token
):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199"
    ) as client:
        result = await client.request(
            method, path, json={}, headers={"authorization": "Bearer " + token}
        )
        assert result.status_code == 403


@pytest.mark.asyncio
async def test_large_signed_preview_separate_from_snapshot(application, monkeypatch):
    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.types import PluginDeclarationV1
    from tests.agent.test_plugin_contract_schema import publication

    value = publication()
    value["tools"][0]["description"] = "真实预览" * 18000
    value["toolCatalogDigest"] = canonical_digest(
        {
            "normalizationVersion": 1,
            "tools": normalize_tools(
                [PluginDeclarationV1.model_validate(value["tools"][0])]
            ),
        }
    )

    async def forbid_connection(*args, **kwargs):
        pytest.fail("offline preview cannot connect to MCP")

    monkeypatch.setattr(
        api.get_plugin_runtime_composition().registry, "connection", forbid_connection
    )
    prefs = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        asyncio.Lock(),
    )

    @asynccontextmanager
    async def public_store():
        yield prefs

    monkeypatch.setattr(api, "public_preferences", public_store)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199"
    ) as client:
        assert (
            await client.put(
                "/plugin-runtime/installations/dlubal-rfem",
                json=value,
                headers={"authorization": "Bearer runtime-test"},
            )
        ).status_code == 200
        result = await client.get(
            "/plugin-runtime/packages/dlubal-rfem/tools",
            headers={"authorization": "Bearer ui-test"},
        )
        assert result.status_code == 200
        assert (
            result.json()["tools"][0]["description"] == value["tools"][0]["description"]
        )
        result = await client.get(
            "/plugin-runtime/status", headers={"authorization": "Bearer runtime-test"}
        )
        assert "真实预览" not in result.text
        assert result.json()["connectors"] == []
    assert not await api.get_plugin_runtime_composition().registry.eligible()


@pytest.mark.asyncio
async def test_publication_raw_utf8_duplicate_source_digest_and_limits(application):
    import json
    from copy import deepcopy

    from tests.agent.test_plugin_contract_schema import publication

    path = "/plugin-runtime/installations/dlubal-rfem"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application),
        base_url="http://127.0.0.1:8199",
        headers={"authorization": "Bearer runtime-test"},
    ) as client:
        valid = json.dumps(publication(), ensure_ascii=False).encode("utf-8")
        assert (
            await client.put(
                path, content=valid + b" " * (4 * 1024 * 1024 - len(valid))
            )
        ).status_code == 200
        assert (
            await client.put(
                path, content=valid + b" " * (4 * 1024 * 1024 + 1 - len(valid))
            )
        ).status_code == 413
        assert (await client.put(path, content=b"\xff")).status_code == 422
        assert (
            await client.put(path, content='{"schemaVersion":1,"schemaVersion":1}')
        ).status_code == 422
        non_json = valid.decode("utf-8").replace('"title": "Dlubal RFEM"', '"title": NaN')
        assert (await client.put(path, content=non_json)).status_code == 422
        overflow = valid.decode("utf-8").replace(
            '"title": "Dlubal RFEM"', '"title": 1e999'
        )
        assert (await client.put(path, content=overflow)).status_code == 422
        finite = valid.decode("utf-8").replace(
            '"title": "Dlubal RFEM"', '"title": 1.25'
        )
        assert (await client.put(path, content=finite)).status_code == 200
        normal_string = valid.decode("utf-8").replace(
            '"title": "Dlubal RFEM"', '"title": "1e999"'
        )
        assert (await client.put(path, content=normal_string)).status_code == 200
        for mutation in (
            "source",
            "digest",
            "duplicate",
            "identity",
            "tool-secret",
            "configuration",
        ):
            value = deepcopy(publication())
            if mutation == "source":
                value["identity"]["sourceIdentity"] = "github:evil/opendesign-plugins"
            elif mutation == "digest":
                value["toolCatalogDigest"] = "sha256:" + "0" * 64
            elif mutation == "duplicate":
                value["tools"].append(value["tools"][0])
            elif mutation == "identity":
                value["identity"]["packageId"] = "rhino"
            elif mutation == "tool-secret":
                value["tools"][0]["_meta"] = {"dlubal-api-key": "PRIVATE-MARKER"}
            else:
                value["configuration"]["values"]["dlubal-api-key"] = "PRIVATE-MARKER"
            result = await client.put(path, json=value)
            assert result.status_code == 422
            assert "PRIVATE-MARKER" not in result.text
        assert (
            await client.put(path + "?debug=true", json=publication())
        ).status_code == 400
        assert (
            await client.put(
                path, json=publication(), headers={"host": "localhost:8199"}
            )
        ).status_code == 400


@pytest.mark.asyncio
async def test_missing_publication_and_stale_publication_fail_closed(
    application, monkeypatch
):
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1
    from tests.agent.test_plugin_contract_schema import publication

    registry = api.get_plugin_runtime_composition().registry
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application),
        base_url="http://127.0.0.1:8199",
        headers={"authorization": "Bearer ui-test"},
    ) as client:
        assert (
            await client.get("/plugin-runtime/packages/dlubal-rfem/tools")
        ).status_code == 409
    initial = InstalledPluginPublicationV1.model_validate(publication())
    await registry.publish(initial)
    stale = await registry.preview("dlubal-rfem")
    payload = publication()
    payload["resourceRevision"] = 2
    await registry.publish(InstalledPluginPublicationV1.model_validate(payload))
    with pytest.raises(PluginRuntimeError, match="publicationChanged"):
        async with registry.publication_boundary(stale):
            pytest.fail("stale publication must not authorize preference update")


def test_official_sdk_store_stable_key_and_production_auth(tmp_path):
    import json
    import shutil
    from pathlib import Path

    from langgraph_sdk import get_sync_client

    from tests.agent.test_plugin_contract_schema import publication
    from tests.support.agent_server_process import (
        running_agent_server,
        stage_fixture_application,
    )

    root = Path(__file__).resolve().parents[2]
    application = stage_fixture_application(
        tmp_path / "application",
        fixture_root=root / "tests/fixtures",
        fixture_names=("deterministic_chat_agent.py",),
        config_name="plugin-preferences.langgraph.json",
    )
    shutil.copytree(root / "app", application / "app")
    (application / "plugin-preferences.langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": "./deterministic_chat_agent.py:agent"},
                "env": {},
                "auth": {
                    "path": "./app/security/auth.py:auth",
                    "disable_studio_auth": True,
                },
                "http": {
                    "app": "./app/control_api/app.py:app",
                    "middleware_order": "auth_first",
                    "enable_custom_route_auth": True,
                },
            }
        ),
        encoding="utf-8",
    )
    runtime_token = "runtime-token-for-stable-preference-test"
    with running_agent_server(
        application,
        workspace_root=root,
        config_name="plugin-preferences.langgraph.json",
        extra_env={
            "AGENT_SERVER_STATE_DIR": str(application / ".langgraph_api"),
            "AGENT_SERVER_RUNTIME_TOKEN": runtime_token,
        },
    ) as server:
        runtime_headers = {"authorization": "Bearer " + runtime_token}
        sdk = get_sync_client(url=server.url, headers=runtime_headers)
        key = "github:XIAOYUGAN666/opendesign-plugins:dlubal-rfem"
        namespace = ("plugin-runtime", "tool-preferences")
        assert sdk.store.get_item(namespace, key) is None
        record = {
            "schemaVersion": 2,
            "identity": publication()["identity"],
            "revision": 1,
            "tools": [],
        }
        sdk.store.put_item(namespace, key, record, index=False)
        assert sdk.store.get_item(namespace, key)["value"] == record
        with httpx.Client(base_url=server.url) as client:
            assert (
                client.put(
                    "/plugin-runtime/installations/dlubal-rfem",
                    json=publication(),
                    headers=runtime_headers,
                ).status_code
                == 200
            )
            path = "/plugin-runtime/packages/dlubal-rfem/tool-preferences"
            ui_headers = {"authorization": "Bearer " + server.ui_token}
            initial = client.get(path, headers=ui_headers)
            assert initial.status_code == 200
            changes = initial.json()["tools"]
            changes[0]["permission"] = "disabled"
            updated = client.put(
                path,
                json={
                    "identity": record["identity"],
                    "expectedRevision": 1,
                    "tools": changes,
                },
                headers=ui_headers,
            )
            assert updated.status_code == 200 and updated.json()["revision"] == 2
            assert sdk.store.get_item(namespace, key)["value"] == updated.json()
            assert client.get(path, headers=runtime_headers).status_code == 403
            for denied_key, headers in (
                (key, ui_headers),
                (key + "/extra", runtime_headers),
                ("github:evil/opendesign-plugins:dlubal-rfem", runtime_headers),
            ):
                denied = client.put(
                    "/store/items",
                    json={
                        "namespace": list(namespace),
                        "key": denied_key,
                        "value": record,
                    },
                    headers=headers,
                )
                assert denied.status_code == 403


def test_official_sdk_attempt_read_uses_production_auth_and_exact_thread_binding(tmp_path):
    import json
    import shutil
    from pathlib import Path
    from uuid import uuid4

    from langgraph_sdk import get_sync_client

    from tests.support.agent_server_process import running_agent_server, stage_fixture_application

    root = Path(__file__).resolve().parents[2]
    application = stage_fixture_application(
        tmp_path / "attempt-reader", fixture_root=root / "tests/fixtures",
        fixture_names=("deterministic_chat_agent.py",), config_name="attempt-reader.langgraph.json",
    )
    shutil.copytree(root / "app", application / "app")
    # Only the external Business API binding observation is a fixture. SDK,
    # server route, authentication and namespace authorization remain actual.
    auth_path = application / "app/security/auth.py"
    with auth_path.open("a", encoding="utf-8") as source:
        source.write('''
async def _fixture_binding(binding):
    import asyncio
    from pathlib import Path
    marker = Path(__file__).parents[2] / "binding-state"
    state = await asyncio.to_thread(lambda: marker.read_text(encoding="utf-8") if marker.exists() else None)
    if state is not None:
        raise Auth.exceptions.HTTPException(status_code=409, detail="WORKSPACE_BINDING_CHANGED" if state == "changed" else "WORKSPACE_UNAVAILABLE")
_revalidate_binding = _fixture_binding
''')
    (application / "attempt-reader.langgraph.json").write_text(json.dumps({
        "dependencies": ["."], "graphs": {"agent": "./deterministic_chat_agent.py:agent"}, "env": {},
        "auth": {"path": "./app/security/auth.py:auth", "disable_studio_auth": True},
    }), encoding="utf-8")
    runtime_token = "isolated-attempt-reader-runtime"
    with running_agent_server(application, workspace_root=root, config_name="attempt-reader.langgraph.json",
        extra_env={"AGENT_SERVER_STATE_DIR": str(application / ".langgraph_api"), "AGENT_SERVER_RUNTIME_TOKEN": runtime_token}) as server:
        ui = get_sync_client(url=server.url, headers={"authorization": "Bearer " + server.ui_token})
        thread = ui.threads.create(graph_id="agent", metadata={"workspace_id": str(uuid4()), "workspace_binding_version": 1})
        namespace = ("approval", "execution-attempts", thread["thread_id"])
        runtime = get_sync_client(url=server.url, headers={"authorization": "Bearer " + runtime_token})
        assert runtime.store.search_items(namespace)["items"] == []
        with httpx.Client(base_url=server.url) as client:
            runtime_headers = {"authorization": "Bearer " + runtime_token}
            denied_namespaces = [namespace[:2], namespace + ("extra",), (*namespace[:2], "invalid-uuid"), (*namespace[:2], str(uuid4()))]
            for denied_namespace in denied_namespaces:
                denied = client.post("/store/items/search", json={"namespace_prefix": list(denied_namespace)}, headers=runtime_headers)
                assert denied.status_code == 403
            denied_ui = client.post("/store/items/search", json={"namespace_prefix": list(namespace)}, headers={"authorization": "Bearer " + server.ui_token})
            assert denied_ui.status_code == 403
            denied_write = client.put("/store/items", json={"namespace": list(namespace), "key": "a" * 64, "value": {"state": "completed"}}, headers=runtime_headers)
            assert denied_write.status_code == 403
            denied_delete = client.request("DELETE", "/store/items", json={"namespace": list(namespace), "key": "a" * 64}, headers=runtime_headers)
            assert denied_delete.status_code == 403
            allowed_get = client.get("/store/items", params={"namespace": ".".join(namespace), "key": "a" * 64}, headers=runtime_headers)
            assert allowed_get.status_code == 200 and allowed_get.json() is None
            assert runtime.store.get_item(namespace, key="a" * 64) is None
            for state in ("changed", "unavailable"):
                (application / "binding-state").write_text(state, encoding="utf-8")
                denied = client.post("/store/items/search", json={"namespace_prefix": list(namespace)}, headers=runtime_headers)
                assert denied.status_code == 403


@pytest.fixture
def application(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8199")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-test")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-test")
    monkeypatch.setattr(api, "get_plugin_runtime_composition", lambda: composition)
    composition = PluginRuntimeComposition()

    @asynccontextmanager
    async def failing_discovery(*args, **kwargs):
        raise PluginRuntimeError("capabilityDrift")
        yield

    monkeypatch.setattr(api, "discover_connector", failing_discovery)
    return Starlette(routes=api.routes)


@pytest.mark.asyncio
async def test_host_snapshot_safe_failure_is_visible_to_ui_without_secret(application):
    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_contract_schema import snapshot as v2_snapshot
    payload = v2_snapshot()
    token = payload["connectors"][0]["bearerToken"]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199"
    ) as client:
        published = await client.put("/plugin-runtime/installations/dlubal-rfem", json=publication(), headers={"authorization": "Bearer runtime-test"})
        assert published.status_code == 200
        response = await client.put(
            "/plugin-runtime/host-snapshot",
            json=payload,
            headers={"authorization": "Bearer runtime-test"},
        )
        assert response.status_code == 200
        assert response.json()["connectors"][0]["status"] == "capabilityDrift"
        assert token not in response.text and "bearerToken" not in response.text
        visible = await client.get(
            "/plugin-runtime/connectors", headers={"authorization": "Bearer ui-test"}
        )
        assert visible.status_code == 200
        assert token not in visible.text


@pytest.mark.parametrize("method,path,token", [
    ("PUT", "/plugin-runtime/host-snapshot", "ui-test"),
    ("POST", "/plugin-runtime/renew", "ui-test"),
    ("GET", "/plugin-runtime/status", "ui-test"),
    ("GET", "/plugin-runtime/connectors", "runtime-test"),
    ("GET", "/plugin-runtime/connectors", "unknown"),
])
@pytest.mark.asyncio
async def test_host_and_ui_roles_are_separate(application, method, path, token):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199") as client:
        response = await client.request(method, path, headers={"authorization": "Bearer " + token}, json={})
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_strict_host_query_duplicate_json_and_bounded_body(application):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199", headers={"authorization": "Bearer runtime-test"}) as client:
        assert (await client.get("/plugin-runtime/status", headers={"host": "localhost:8199"})).status_code == 400
        assert (await client.get("/plugin-runtime/status?token=x")).status_code == 400
        assert (await client.post("/plugin-runtime/renew", content='{"revision":1,"revision":2}')).status_code == 422
        assert (await client.put("/plugin-runtime/host-snapshot", content="x" * 65537)).status_code == 413


@pytest.mark.asyncio
@pytest.mark.parametrize("field,value", [("url", "http://elsewhere/mcp"), ("headers", {}),
    ("tool", "run_rfem_script"), ("args", {}), ("script", "print(1)"), ("pid", 123), ("path", "C:/private")])
async def test_fixed_diagnostics_reject_arbitrary_invocation_fields(application, field, value):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199",
                                 headers={"authorization": "Bearer ui-test"}) as client:
        response = await client.post("/plugin-runtime/connectors/ci_" + "1" * 32 + "/diagnostics/rfem",
                                     json={"expectedGeneration": 1, "expectedRevision": 1, "kind": "health", field: value})
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_tool_risk_comes_from_discovery(application, monkeypatch):
    identity = "ci_" + "1" * 32
    names = ("read", "write", "unknown")
    digest = "sha256:" + "a" * 64
    descriptor = SimpleNamespace(packageId="dlubal-rfem", generation=1)
    discovered = SimpleNamespace(
        digest=digest,
        descriptors=tuple({"name": name, "inputSchema": {"type": "object"}} for name in names),
        catalog=SimpleNamespace(tools_by_adapter_name={
            identity + "_" + name: SimpleNamespace(risk=risk)
            for name, risk in zip(names, ("read_only", "write", "unknown"))
        }),
    )

    async def connection(connector_id, **kwargs):
        assert connector_id == identity
        return descriptor, discovered

    composition = api.get_plugin_runtime_composition()
    monkeypatch.setattr(composition.registry, "connection", connection)
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock()
    )

    @asynccontextmanager
    async def public_store():
        yield preferences

    monkeypatch.setattr(api, "public_preferences", public_store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(application), base_url="http://127.0.0.1:8199",
                                 headers={"authorization": "Bearer ui-test"}) as client:
        result = await client.get(f"/plugin-runtime/connectors/{identity}/tools")
    assert result.status_code == 200
    assert {tool["nativeToolName"]: tool["risk"] for tool in result.json()["tools"]} == {
        "read": "read_only", "write": "write", "unknown": "unknown"
    }


@pytest.mark.asyncio
async def test_group_preference_update_is_atomic():
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())), asyncio.Lock()
    )
    identity = "ci_" + "1" * 32
    names = {"read_one", "read_two", "write_one"}
    from app.agent.plugin_runtime.types import ToolPreferenceV1

    changes = [
        ToolPreferenceV1(nativeToolName=name, enabled=False, approval="block")
        for name in ("read_one", "read_two")
    ]
    saved = await preferences.update(identity, names, 1, changes)
    assert saved.revision == 2
    assert all(not saved.selection(name).enabled for name in ("read_one", "read_two"))
    with pytest.raises(PluginRuntimeError, match="preferenceConflict"):
        await preferences.update(identity, names, 1, changes)
    with pytest.raises(PluginRuntimeError, match="unknownTool"):
        await preferences.update(identity, names, 2, changes + [
            ToolPreferenceV1(nativeToolName="not_in_catalog", enabled=False, approval="block")
        ])
    reloaded = await preferences.read(identity, names)
    assert reloaded.revision == 2
    assert reloaded.tools == saved.tools
