from __future__ import annotations

import inspect
import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastmcp import Client

from dlubal_rfem_mcp import PROVIDER_ID
from dlubal_rfem_mcp.logging_config import JSONFormatter
from dlubal_rfem_mcp.server import (
    TOOL_NAMES,
    app_visibility_snapshot,
    create_app,
    make_lazy_runtime,
    mcp,
)
from dlubal_rfem_mcp.script_runner import (
    ExecutionGate,
    RfemBusy,
    ScriptExecutionResult,
    ScriptRejected,
    UserScriptError,
)


OPENAI_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


class StubRunner:
    def __init__(self, outcome: ScriptExecutionResult | Exception) -> None:
        self.outcome = outcome
        self.calls: list[str] = []
        self.gate = ExecutionGate()

    def execute(self, code: str) -> ScriptExecutionResult:
        self.calls.append(code)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def successful_result(*, truncated: bool = False) -> ScriptExecutionResult:
    return ScriptExecutionResult(
        stdout="[Z-axis: UP, gravity_sign=-1]\n42\n",
        stdoutTruncated=truncated,
        durationMs=12,
        orientation="zUp",
        warnings=[],
    )


async def list_tools_by_name(app) -> dict[str, object]:
    maybe_tools = app.list_tools()
    tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
    return {tool.name: tool for tool in tools}


def audit_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        record
        for record in caplog.records
        if record.name == "dlubal_rfem_mcp.audit"
    ]


def test_json_formatter_emits_safe_audit_fields() -> None:
    from dlubal_rfem_mcp.logging_config import JSONFormatter

    record = logging.LogRecord(
        "dlubal_rfem_mcp.audit",
        logging.INFO,
        __file__,
        1,
        "MCP tool call",
        (),
        None,
    )
    record.tool_name = "run_rfem_script"
    record.request_id = "request-1"
    record.argument_schema_hash = "0123456789abcdef"
    record.status = "completed"
    record.error_kind = None
    record.duration_ms = 12

    payload = json.loads(JSONFormatter().format(record))

    assert payload["logger"] == "dlubal_rfem_mcp.audit"
    assert payload["tool_name"] == "run_rfem_script"
    assert payload["request_id"] == "request-1"
    assert payload["argument_schema_hash"] == "0123456789abcdef"
    assert payload["status"] == "completed"
    assert payload["duration_ms"] == 12
    assert "api_key" not in payload
    assert "client_ip" not in payload
    assert "exception" not in payload


def test_tool_names_define_fastmcp_provider_contract() -> None:
    assert TOOL_NAMES == (
        "health_check",
        "run_rfem_script",
        "inspect_rfem_api",
    )


def test_tool_names_do_not_expose_prefixed_aliases() -> None:
    assert "dlubal_rfem_health_check" not in TOOL_NAMES
    assert "dlubal_rfem_run_rfem_script" not in TOOL_NAMES
    assert "dlubal_rfem_inspect_rfem_api" not in TOOL_NAMES


def test_fastmcp_app_is_named_for_desktop_provider() -> None:
    assert mcp.name == PROVIDER_ID


def test_fastmcp_server_exposes_provider_version_and_safe_validation() -> None:
    from dlubal_rfem_mcp import SERVER_VERSION

    app = create_app()

    assert app.version == SERVER_VERSION
    assert app.strict_input_validation is True
    assert app._mask_error_details is True


@pytest.mark.asyncio
async def test_create_app_registers_minimal_official_tools(tmp_path: Path) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    tools = await list_tools_by_name(app)
    assert set(tools) == set(TOOL_NAMES)
    assert len(tools) == 3


@pytest.mark.asyncio
async def test_rfem_tools_expose_annotations_and_tags(tmp_path: Path) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    tools = await list_tools_by_name(app)

    for name in TOOL_NAMES:
        assert tools[name].annotations is not None, name
        assert tools[name].tags, name
        assert "rfem" in tools[name].tags

    assert tools["health_check"].annotations.readOnlyHint is True
    assert tools["inspect_rfem_api"].annotations.readOnlyHint is True

    script = tools["run_rfem_script"].annotations
    assert script.readOnlyHint is False
    assert script.destructiveHint is True
    assert script.idempotentHint is False


@pytest.mark.asyncio
async def test_rfem_tools_have_visibility_group_tags(tmp_path: Path) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    tools = await list_tools_by_name(app)

    assert {"rfem", "read", "health"}.issubset(
        tools["health_check"].tags
    )
    assert {"rfem", "read", "schema"}.issubset(
        tools["inspect_rfem_api"].tags
    )
    assert {"rfem", "execute", "script", "destructive"}.issubset(
        tools["run_rfem_script"].tags
    )


@pytest.mark.asyncio
async def test_run_rfem_script_description_matches_official_guidance(
    tmp_path: Path,
) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    tools = await list_tools_by_name(app)
    description = tools["run_rfem_script"].description

    assert "CRITICAL DATA TYPES (Protobuf gRPC)" in description
    assert "definition_nodes, nodes, members: ALWAYS int lists" in description
    assert "Example" in description
    assert "simply supported beam" in description
    assert "inspect_rfem_api" in description
    assert "dlubal_rfem_inspect_rfem_api" not in description
    normalized = " ".join(description.split()).lower()
    assert "first tool for any rfem interaction" not in normalized
    assert "health_check" in description
    assert (
        "When an installed RFEM API identifier or signature is uncertain, "
        "use inspect_rfem_api before writing the script."
    ) in description
    assert (
        "Before changing RFEM, query the current state. The script must verify "
        "its explicit target model/object and required preconditions, then abort "
        "when they do not match."
    ) in description
    assert (
        "A timeout, connection loss, or error can leave RFEM external state "
        "unknown; query state before retrying and never blindly rerun the script."
    ) in description
    assert (
        "A successful script result alone does not verify the requested "
        "postcondition; query RFEM afterwards."
    ) in description


@pytest.mark.asyncio
async def test_fastmcp_visibility_disable_and_enable_tool(tmp_path: Path) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    app.disable(names={"run_rfem_script"}, components={"tool"})
    disabled_tools = await list_tools_by_name(app)

    assert "run_rfem_script" not in disabled_tools

    app.enable(names={"run_rfem_script"}, components={"tool"})
    enabled_tools = await list_tools_by_name(app)

    assert "run_rfem_script" in enabled_tools


@pytest.mark.asyncio
async def test_disabled_tool_cannot_be_called(tmp_path: Path) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)
    app.disable(names={"run_rfem_script"}, components={"tool"})

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print('blocked')"},
            raise_on_error=False,
        )

    assert result.is_error is True


@pytest.mark.asyncio
async def test_visibility_snapshot_lists_all_tools_with_enabled_state(
    tmp_path: Path,
) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)
    app.disable(names={"run_rfem_script"}, components={"tool"})

    snapshot = await app_visibility_snapshot(app)
    tools = {tool["name"]: tool for tool in snapshot["tools"]}

    assert snapshot["serverId"] == PROVIDER_ID
    assert set(tools) == set(TOOL_NAMES)
    assert tools["health_check"]["enabled"] is True
    assert tools["inspect_rfem_api"]["enabled"] is True
    assert tools["run_rfem_script"]["enabled"] is False
    assert all(tool["key"] == "tool:" + tool["name"] for tool in snapshot["tools"])


@pytest.mark.asyncio
async def test_inspect_rfem_api_delegates_to_installed_api_inspector(
    tmp_path: Path,
) -> None:
    inspector = MagicMock(return_value="LoadCase fields")
    del tmp_path
    app = create_app(api_inspector=inspector)

    async with Client(app) as client:
        result = await client.call_tool(
            "inspect_rfem_api", {"query": "LoadCase"}
        )

    assert result.data == "LoadCase fields"
    inspector.assert_called_once_with("LoadCase")


@pytest.mark.asyncio
async def test_run_script_returns_text_and_structured_content() -> None:
    runner = StubRunner(successful_result())
    app = create_app(runner=runner, api_inspector=lambda query: query)

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(42)"},
            raise_on_error=False,
        )

    assert result.is_error is False
    assert result.content[0].text == "Output:\n[Z-axis: UP, gravity_sign=-1]\n42\n"
    assert result.structured_content == successful_result().model_dump(by_alias=True)
    assert runner.calls == ["print(42)"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        RfemBusy(RfemBusy.client_message),
        UserScriptError("ValueError: safe message"),
    ],
)
async def test_domain_failure_uses_mcp_error_channel(error: Exception) -> None:
    app = create_app(runner=StubRunner(error), api_inspector=lambda query: query)

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(42)"},
            raise_on_error=False,
        )

    assert result.is_error is True
    assert "Traceback" not in result.content[0].text


@pytest.mark.asyncio
async def test_run_script_declares_business_output_schema() -> None:
    app = create_app(runner=StubRunner(successful_result()))
    tools = await list_tools_by_name(app)

    assert tools["run_rfem_script"].output_schema == (
        ScriptExecutionResult.model_json_schema(by_alias=True)
    )
    assert tools["run_rfem_script"].parameters["properties"]["code"]["description"]


@pytest.mark.asyncio
async def test_internal_runner_error_is_masked() -> None:
    app = create_app(runner=StubRunner(RuntimeError("private failure")))

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(42)"},
            raise_on_error=False,
        )

    assert result.is_error is True
    assert "private failure" not in result.content[0].text
    assert "Traceback" not in result.content[0].text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("result", "expected_text"),
    [
        (
            ScriptExecutionResult(
                stdout="",
                stdoutTruncated=False,
                durationMs=1,
                orientation="zUp",
                warnings=[],
            ),
            "Command executed. (No textual output)",
        ),
        (
            successful_result(truncated=True),
            "Output (truncated):\n[Z-axis: UP, gravity_sign=-1]\n42\n",
        ),
    ],
)
async def test_run_script_text_marks_empty_and_truncated_output(
    result: ScriptExecutionResult,
    expected_text: str,
) -> None:
    app = create_app(runner=StubRunner(result))

    async with Client(app) as client:
        call = await client.call_tool("run_rfem_script", {"code": "print(42)"})

    assert call.content[0].text == expected_text


@pytest.mark.asyncio
async def test_health_check_returns_unconfigured_as_a_successful_diagnostic() -> None:
    app = create_app(runner=StubRunner(successful_result()))

    async with Client(app) as client:
        result = await client.call_tool("health_check", {}, raise_on_error=False)

    assert result.is_error is False
    assert result.data["apiStatus"] == "unconfigured"


@pytest.mark.asyncio
async def test_audit_middleware_records_shape_without_values_or_output(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_code = "print('secret-script-body')"
    control_token = "desktop-control-token"
    api_key = "rfem-api-key"
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", control_token)
    monkeypatch.setenv("DLUBAL_RFEM_API_KEY", api_key)
    app = create_app(
        runner=StubRunner(successful_result()),
        api_inspector=lambda query: query,
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool(
                "run_rfem_script",
                {"code": secret_code},
            )

    assert result.is_error is False
    records = audit_records(caplog)
    assert len(records) == 1
    record = records[0]
    assert record.tool_name == "run_rfem_script"
    assert record.status == "completed"
    assert isinstance(record.duration_ms, int)
    assert re.fullmatch(r"[0-9a-f]{16}", record.argument_schema_hash)
    rendered = JSONFormatter().format(record)
    for forbidden in [secret_code, "secret-script-body", control_token, api_key, "Output:"]:
        assert forbidden not in rendered


@pytest.mark.asyncio
async def test_audit_middleware_records_safe_failure_kind(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(
        runner=StubRunner(ScriptRejected("Access to 'open' is not allowed.")),
        api_inspector=lambda query: query,
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool(
                "run_rfem_script",
                {"code": "open('secret.txt')"},
                raise_on_error=False,
            )

    assert result.is_error is True
    assert "Access to 'open' is not allowed." in result.content[0].text
    records = audit_records(caplog)
    assert len(records) == 1
    record = records[0]
    assert record.tool_name == "run_rfem_script"
    assert record.status == "failed"
    assert record.error_kind == "ToolError"
    assert "secret.txt" not in JSONFormatter().format(record)


@pytest.mark.asyncio
async def test_inspect_rfem_api_audits_success_and_failure(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(api_inspector=lambda query: "LoadCase fields")

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool("inspect_rfem_api", {"query": "LoadCase"})

    assert result.data == "LoadCase fields"
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "inspect_rfem_api"
    assert records[0].status == "completed"

    def failing_inspector(_: str) -> str:
        raise RuntimeError("inspect boom")

    failing_app = create_app(api_inspector=failing_inspector)
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(failing_app) as client:
            failed = await client.call_tool(
                "inspect_rfem_api",
                {"query": "LoadCase"},
                raise_on_error=False,
            )

    assert failed.is_error is True
    assert "inspect boom" not in failed.content[0].text
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "inspect_rfem_api"
    assert records[0].status == "failed"
    assert records[0].error_kind == "ToolError"


@pytest.mark.asyncio
async def test_health_check_does_not_emit_tool_audit_log(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    del tmp_path
    app = create_app(api_inspector=lambda query: query)

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            await client.call_tool("health_check", {})

    assert audit_records(caplog) == []


def test_lazy_runtime_initializes_exactly_once_under_concurrency() -> None:
    calls = 0
    start = threading.Barrier(3)
    bundle = object()

    def factory():
        nonlocal calls
        time.sleep(0.05)
        calls += 1
        return bundle

    runtime = make_lazy_runtime(factory)

    def invoke():
        start.wait()
        return runtime()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(invoke) for _ in range(2)]
        start.wait()
        results = [future.result() for future in futures]

    assert results == [bundle, bundle]
    assert calls == 1


def test_lazy_runtime_does_not_cache_initialization_failure() -> None:
    calls = 0
    bundle = object()

    def factory():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("temporary")
        return bundle

    runtime = make_lazy_runtime(factory)
    with pytest.raises(RuntimeError, match="temporary"):
        runtime()

    assert runtime() is bundle
    assert calls == 2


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
