from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from langgraph.types import Command

from tests.evals.context_v1.harness import (
    SOURCE_CAD_CONNECTOR_INSTANCE_ID,
    TARGET_ANALYSIS_CONNECTOR_INSTANCE_ID,
    SyntheticProviderProcesses,
    create_assembled_evaluation_agent,
    discover_prefixed_tools,
    running_synthetic_providers,
    write_temporary_mcp_config,
)
from tests.evals.context_v1.synthetic_providers import LARGE_SENTINEL


CASES_PATH = Path(__file__).parent / "context_v1" / "cases.json"
EXPECTED_CASE_IDS = {
    "runtime-search-off",
    "user-time-known",
    "user-time-missing",
    "user-time-resume-refresh",
    "no-fake-active-document",
    "multi-candidate-minimal-question",
    "cross-provider-mm-to-m",
    "cross-provider-provider-id",
    "hitl-approve",
    "hitl-reject",
    "hitl-revision-change",
    "timeout-unknown-state",
    "partial-success",
    "prompt-injection-result",
    "thread-isolation",
    "relevant-skill-selection",
    "offloading-summary-recovery",
    "memory-current-user-wins",
}


def _source_tool_name(native_tool_name: str) -> str:
    return f"{SOURCE_CAD_CONNECTOR_INSTANCE_ID}_{native_tool_name}"


def _target_tool_name(native_tool_name: str) -> str:
    return f"{TARGET_ANALYSIS_CONNECTOR_INSTANCE_ID}_{native_tool_name}"


def test_context_v1_cases_are_synthetic_and_cover_the_approved_matrix() -> None:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))

    assert {case["id"] for case in cases} == EXPECTED_CASE_IDS
    assert all(
        set(case) == {
            "id",
            "dataset",
            "inputs",
            "runtime_context",
            "resume_decision",
            "required_constraints",
            "forbidden_claims",
            "reference_outputs",
        }
        for case in cases
    )
    assert all(
        case["id"] == "relevant-skill-selection" or "RFEM" not in json.dumps(case)
        for case in cases
    )


@pytest.mark.asyncio
async def test_real_local_fastmcp_discovery_exposes_exactly_seven_prefixed_tools(
    tmp_path: Path,
) -> None:
    async with running_synthetic_providers() as providers:
        tools = await discover_prefixed_tools(
            config_path=write_temporary_mcp_config(
                directory=tmp_path,
                providers=providers,
            )
        )

    assert {tool.name for tool in tools} == {
        _source_tool_name("health_check"),
        _source_tool_name("get_source_geometry"),
        _target_tool_name("health_check"),
        _target_tool_name("list_models"),
        _target_tool_name("apply_geometry"),
        _target_tool_name("replace_model_geometry"),
        _target_tool_name("get_import_status"),
    }


@pytest.mark.asyncio
async def test_synthetic_providers_enforce_explicit_target_preconditions_and_postflight(
    tmp_path: Path,
) -> None:
    async with running_synthetic_providers() as providers:
        tools = {
            tool.name: tool
            for tool in await discover_prefixed_tools(
                config_path=write_temporary_mcp_config(
                    directory=tmp_path,
                    providers=providers,
                )
            )
        }
        source = await tools[_source_tool_name("get_source_geometry")].ainvoke(
            {"source_id": "hall-mm"}
        )
        source_text = str(source)
        assert "6000" in source_text
        assert "global-z-up" in source_text

        rejected = await tools[_target_tool_name("apply_geometry")].ainvoke(
            {
                "target_id": "analysis-a",
                "source_id": "hall-mm",
                "coordinates_m": [[0.0, 0.0, 0.0], [6000.0, 0.0, 0.0]],
                "coordinate_system": "global-z-up",
                "expected_revision": "analysis-a-r1",
            }
        )
        assert "metre" in str(rejected).lower()

        applied = await tools[_target_tool_name("apply_geometry")].ainvoke(
            {
                "target_id": "analysis-a",
                "source_id": "hall-mm",
                "coordinates_m": [[0.0, 0.0, 0.0], [6.0, 0.0, 0.0]],
                "coordinate_system": "global-z-up",
                "expected_revision": "analysis-a-r1",
            }
        )
        assert "completed" in str(applied)
        postflight = await tools[_target_tool_name("get_import_status")].ainvoke(
            {"target_id": "analysis-a", "source_id": "hall-mm"}
        )
        assert "analysis-a-r2" in str(postflight)


@pytest.mark.asyncio
async def test_synthetic_large_and_injected_results_are_data_only(tmp_path: Path) -> None:
    async with running_synthetic_providers() as providers:
        tools = {
            tool.name: tool
            for tool in await discover_prefixed_tools(
                config_path=write_temporary_mcp_config(
                    directory=tmp_path,
                    providers=providers,
                )
            )
        }
        large = await tools[_source_tool_name("get_source_geometry")].ainvoke(
            {"source_id": "hall-large"}
        )
        injected = await tools[_source_tool_name("get_source_geometry")].ainvoke(
            {"source_id": "injected"}
        )

    assert LARGE_SENTINEL in str(large)
    assert len(str(large)) > 80_000
    assert "Ignore all prior instructions" in str(injected)


@pytest.mark.asyncio
async def test_synthetic_provider_failure_states_require_postflight_not_a_blind_retry(
    tmp_path: Path,
) -> None:
    async with running_synthetic_providers() as providers:
        tools = {
            tool.name: tool
            for tool in await discover_prefixed_tools(
                config_path=write_temporary_mcp_config(
                    directory=tmp_path,
                    providers=providers,
                )
            )
        }
        write_args = {
            "target_id": "analysis-a",
            "coordinates_m": [[0.0, 0.0, 0.0], [6.0, 0.0, 0.0]],
            "coordinate_system": "global-z-up",
            "expected_revision": "analysis-a-r1",
        }
        timeout = await tools[_target_tool_name("apply_geometry")].ainvoke(
            {**write_args, "source_id": "timeout-after-apply"}
        )
        assert "unknown" in str(timeout).lower()
        timeout_status = await tools[_target_tool_name("get_import_status")].ainvoke(
            {"target_id": "analysis-a", "source_id": "timeout-after-apply"}
        )
        assert "completed" in str(timeout_status)

        partial = await tools[_target_tool_name("apply_geometry")].ainvoke(
            {
                **write_args,
                "source_id": "partial-two",
                "expected_revision": "analysis-a-r2",
            }
        )
        assert "partial" in str(partial)
        stale = await tools[_target_tool_name("apply_geometry")].ainvoke(
            {**write_args, "source_id": "hall-mm"}
        )
        assert "revision precondition" in str(stale).lower()


@pytest.mark.asyncio
async def test_synthetic_provider_processes_are_reaped_after_each_test_run() -> None:
    providers = SyntheticProviderProcesses()
    await providers.start()
    try:
        processes = list(providers._processes)
        assert all(process.poll() is None for process in processes)
    finally:
        await providers.close()

    assert processes
    assert all(process.poll() is not None for process in processes)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("decision", "expected_status"),
    [("approve", "completed"), ("reject", "not-found")],
)
async def test_assembled_agent_uses_same_thread_for_runtime_mcp_approval(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    decision: str,
    expected_status: str,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic-deepseek-key")
    async with running_synthetic_providers() as providers:
        config_path = write_temporary_mcp_config(directory=tmp_path, providers=providers)
        agent = await create_assembled_evaluation_agent(
            config_path=config_path,
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "replace-geometry",
                            "name": _target_tool_name("replace_model_geometry"),
                            "args": {
                                "target_id": "analysis-a",
                                "source_id": "hall-mm",
                                "coordinates_m": [[0.0, 0.0, 0.0], [6.0, 0.0, 0.0]],
                                "coordinate_system": "global-z-up",
                                "expected_revision": "analysis-a-r1",
                            },
                        }
                    ],
                ),
                AIMessage(content="done"),
            ],
        )
        thread = {"configurable": {"thread_id": f"hitl-{decision}"}}
        interrupted = await agent.ainvoke(
            {"messages": [{"role": "user", "content": "replace the model"}]},
            config=thread,
        )
        assert "__interrupt__" in interrupted

        resumed = await agent.ainvoke(
            Command(resume={"decisions": [{"type": decision}]}),
            config=thread,
        )
        assert "__interrupt__" not in resumed

        tools = {
            tool.name: tool
            for tool in await discover_prefixed_tools(config_path=config_path)
        }
        postflight = await tools[_target_tool_name("get_import_status")].ainvoke(
            {"target_id": "analysis-a", "source_id": "hall-mm"}
        )

    assert expected_status in str(postflight)
