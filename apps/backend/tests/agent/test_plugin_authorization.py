from types import SimpleNamespace

import pytest

from src.interfaces.langgraph.auth import authenticate, allow_workspace_runtime_store


@pytest.mark.asyncio
async def test_plugin_roles_and_exact_store_namespace(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "test-runtime")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui")
    assert "plugin-runtime:host" not in (await authenticate("Bearer test-runtime"))["permissions"]
    assert "plugin-runtime:ui" in (await authenticate("Bearer test-ui"))["permissions"]
    for role, namespace, key, expected in [
        ("runtime", ["plugin-runtime", "tool-preferences"], "ci_" + "1" * 32, False),
        ("ui", ["plugin-runtime", "tool-preferences"], "ci_" + "1" * 32, False),
        ("control", ["plugin-runtime", "tool-preferences"], "ci_" + "1" * 32, False),
        ("runtime", ["plugin-runtime"], "ci_" + "1" * 32, False),
        ("runtime", ["plugin-runtime", "tool-preferences", "extra"], "ci_" + "1" * 32, False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "*", False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:dlubal-rfem", False),
        ("ui", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:dlubal-rfem", False),
        ("control", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:dlubal-rfem", False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:evil/opendesign-plugins:dlubal-rfem", False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:rfem--test", False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:rfem/extra", False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:" + "x" * 65, False),
        ("runtime", ["plugin-runtime", "tool-preferences"], "github:XIAOYUGAN666/opendesign-plugins:rfem\n", False),
    ]:
        ctx = SimpleNamespace(user=SimpleNamespace(identity=role))
        assert await allow_workspace_runtime_store(ctx, {"namespace": namespace, "key": key}) is expected
