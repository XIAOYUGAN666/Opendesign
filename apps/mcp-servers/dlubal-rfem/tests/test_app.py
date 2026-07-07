from __future__ import annotations

import inspect
import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastmcp import Client
from pydantic import SecretStr

from dlubal_rfem_mcp import PROVIDER_ID
from dlubal_rfem_mcp.server import (
    TOOL_NAMES,
    app_visibility_snapshot,
    create_app,
    mcp,
)
from dlubal_rfem_mcp.settings import Settings


OPENAI_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def make_settings(tmp_path: Path) -> Settings:
    del tmp_path
    return Settings(api_key=SecretStr("secret"))


class FakeApp:
    def value(self) -> int:
        return 42


def make_session(active_app: object | None = None) -> SimpleNamespace:
    @contextmanager
    def connection():
        yield active_app or object()

    return SimpleNamespace(is_connected=lambda: True, connection=connection)


async def list_tools_by_name(app) -> dict[str, object]:
    maybe_tools = app.list_tools()
    tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
    return {tool.name: tool for tool in tools}


def test_tool_names_define_fastmcp_provider_contract() -> None:
    assert TOOL_NAMES == (
        "dlubal_rfem_health_check",
        "dlubal_rfem_run_rfem_script",
        "dlubal_rfem_inspect_rfem_api",
    )


def test_fastmcp_app_is_named_for_desktop_provider() -> None:
    assert mcp.name == PROVIDER_ID


@pytest.mark.asyncio
async def test_create_app_registers_minimal_official_tools(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    tools = await list_tools_by_name(app)
    assert set(tools) == set(TOOL_NAMES)
    assert len(tools) == 3


@pytest.mark.asyncio
async def test_rfem_tools_expose_annotations_and_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    tools = await list_tools_by_name(app)

    for name in TOOL_NAMES:
        assert tools[name].annotations is not None, name
        assert tools[name].tags, name
        assert "rfem" in tools[name].tags

    assert tools["dlubal_rfem_health_check"].annotations.readOnlyHint is True
    assert tools["dlubal_rfem_inspect_rfem_api"].annotations.readOnlyHint is True

    script = tools["dlubal_rfem_run_rfem_script"].annotations
    assert script.readOnlyHint is False
    assert script.destructiveHint is True


@pytest.mark.asyncio
async def test_rfem_tools_have_visibility_group_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    tools = await list_tools_by_name(app)

    assert {"rfem", "read", "health"}.issubset(
        tools["dlubal_rfem_health_check"].tags
    )
    assert {"rfem", "read", "schema"}.issubset(
        tools["dlubal_rfem_inspect_rfem_api"].tags
    )
    assert {"rfem", "execute", "script", "destructive"}.issubset(
        tools["dlubal_rfem_run_rfem_script"].tags
    )


@pytest.mark.asyncio
async def test_fastmcp_visibility_disable_and_enable_tool(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
    disabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" not in disabled_tools

    app.enable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
    enabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" in enabled_tools


@pytest.mark.asyncio
async def test_disabled_tool_cannot_be_called(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )
    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "print('blocked')"},
            raise_on_error=False,
        )

    assert result.is_error is True


@pytest.mark.asyncio
async def test_visibility_snapshot_lists_all_tools_with_enabled_state(
    tmp_path: Path,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )
    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})

    snapshot = await app_visibility_snapshot(app)
    tools = {tool["name"]: tool for tool in snapshot["tools"]}

    assert snapshot["serverId"] == PROVIDER_ID
    assert set(tools) == set(TOOL_NAMES)
    assert tools["dlubal_rfem_health_check"]["enabled"] is True
    assert tools["dlubal_rfem_inspect_rfem_api"]["enabled"] is True
    assert tools["dlubal_rfem_run_rfem_script"]["enabled"] is False
    assert all(tool["key"] == "tool:" + tool["name"] for tool in snapshot["tools"])


@pytest.mark.asyncio
async def test_inspect_rfem_api_delegates_to_installed_api_inspector(
    tmp_path: Path,
) -> None:
    inspector = MagicMock(return_value="LoadCase fields")
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=inspector,
    )

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_inspect_rfem_api", {"query": "LoadCase"}
        )

    assert result.data == "LoadCase fields"
    inspector.assert_called_once_with("LoadCase")


@pytest.mark.asyncio
async def test_run_rfem_script_executes_in_tools_with_session(tmp_path: Path) -> None:
    active_app = FakeApp()
    connection_count = 0

    @contextmanager
    def connection():
        nonlocal connection_count
        connection_count += 1
        yield active_app

    session = SimpleNamespace(is_connected=lambda: True, connection=connection)
    app = create_app(
        make_settings(tmp_path),
        session=session,
        rfem_module=SimpleNamespace(answer=7),
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "print(app.value(), rfem.answer)"},
        )

    assert result.data == "Output:\n42 7\n"
    assert connection_count == 1


@pytest.mark.asyncio
async def test_run_rfem_script_uses_official_sandbox_surface(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(FakeApp()),
        rfem_module=SimpleNamespace(),
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "print(getattr(app, 'value')())"},
        )

    assert result.data == "Output:\n42\n"


@pytest.mark.asyncio
async def test_run_rfem_script_returns_runtime_error_text(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(FakeApp()),
        rfem_module=SimpleNamespace(),
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "raise ValueError('visible-details')"},
        )

    assert "RuntimeError:" in result.data
    assert "ValueError: visible-details" in result.data


def test_server_tool_names_are_openai_function_compatible() -> None:
    assert all(OPENAI_TOOL_NAME_PATTERN.fullmatch(name) for name in TOOL_NAMES)


def test_package_main_runs_package_mcp_without_loading_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dlubal_rfem_mcp import __main__ as package_main

    calls: list[dict[str, object]] = []
    setup_calls: list[object] = []
    monkeypatch.setenv("PORT", "9876")
    monkeypatch.setattr(
        package_main,
        "mcp",
        SimpleNamespace(run=lambda **kwargs: calls.append(kwargs)),
    )
    monkeypatch.setattr(
        package_main,
        "setup_logging",
        lambda: setup_calls.append(True),
    )

    package_main.main()

    assert setup_calls == [True]
    assert calls == [
        {
            "transport": "http",
            "host": "127.0.0.1",
            "port": 9876,
            "path": "/mcp",
        }
    ]
