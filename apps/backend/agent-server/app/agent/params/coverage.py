from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Mapping


ParameterStatus = Literal["active", "omitted_default", "runtime_owned"]


@dataclass(frozen=True)
class ParameterCoverage:
    name: str
    status: ParameterStatus
    owner_module: str
    passed: bool
    reason: str


CREATE_DEEP_AGENT_PARAM_NAMES = (
    "model",
    "tools",
    "system_prompt",
    "middleware",
    "subagents",
    "skills",
    "memory",
    "permissions",
    "backend",
    "interrupt_on",
    "response_format",
    "state_schema",
    "context_schema",
    "checkpointer",
    "store",
    "debug",
    "name",
    "cache",
)


def _entry(
    name: str,
    status: ParameterStatus,
    owner_module: str,
    passed: bool,
    reason: str,
) -> ParameterCoverage:
    return ParameterCoverage(
        name=name,
        status=status,
        owner_module=owner_module,
        passed=passed,
        reason=reason,
    )


PARAMETER_COVERAGE: dict[str, ParameterCoverage] = {
    "model": _entry(
        "model",
        "active",
        "app.agent.params.model",
        True,
        "Server allowlist model object.",
    ),
    "tools": _entry(
        "tools", "active", "app.agent.params.tools", True, "Native and MCP tools."
    ),
    "system_prompt": _entry(
        "system_prompt",
        "active",
        "app.agent.params.system_prompt",
        True,
        "Domain-neutral production behavior prompt.",
    ),
    "middleware": _entry(
        "middleware",
        "active",
        "app.agent.params.middleware",
        True,
        "Runtime tool selection, MCP discovery/execution registry, approval policy with per-batch official HITL, retry, and model selection middleware.",
    ),
    "subagents": _entry(
        "subagents",
        "active",
        "app.agent.params.subagents",
        True,
        "Optional read-only knowledge-base retrieval in a scoped knowledge-researcher; no global delegation requirement.",
    ),
    "skills": _entry(
        "skills",
        "active",
        "app.agent.params.skills",
        True,
        "Mounts Deep Agents SKILL.md source paths.",
    ),
    "memory": _entry(
        "memory",
        "active",
        "app.agent.params.memory",
        True,
        "Read-only disk-backed Deep Agents memory source path.",
    ),
    "permissions": _entry(
        "permissions",
        "active",
        "app.agent.params.permissions",
        True,
        "Filesystem write denial for mounted skills and memory.",
    ),
    "backend": _entry(
        "backend",
        "active",
        "app.agent.params.backend",
        True,
        "CompositeBackend for state files plus read-only disk skills and memory mounts.",
    ),
    "interrupt_on": _entry(
        "interrupt_on",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "The approval adapter configures official HumanInTheLoopMiddleware per run from execute plus the resolved MCP catalog, using conditional when and safe display arguments.",
    ),
    "response_format": _entry(
        "response_format",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "No default structured response is requested; artifact output is disabled until a product consumer exists.",
    ),
    "state_schema": _entry(
        "state_schema",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "Approval middleware contributes its state schema; top-level assembly stays a pure official parameter collector.",
    ),
    "context_schema": _entry(
        "context_schema",
        "active",
        "app.agent.params.context_schema",
        True,
        "Runtime context accepted by official invoke context.",
    ),
    "checkpointer": _entry(
        "checkpointer",
        "runtime_owned",
        "app.agent.params.coverage",
        False,
        "Production checkpointing is owned by LangGraph Agent Server runtime.",
    ),
    "store": _entry(
        "store",
        "runtime_owned",
        "app.agent.params.coverage",
        False,
        "LangGraph Agent Server runtime owns BaseStore provisioning; no app-defined store is passed.",
    ),
    "debug": _entry(
        "debug",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "Uses official default False.",
    ),
    "name": _entry(
        "name",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "Graph identity comes from langgraph.json.",
    ),
    "cache": _entry(
        "cache",
        "omitted_default",
        "app.agent.params.coverage",
        False,
        "No app cache layer is configured.",
    ),
}

ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES = frozenset(
    name for name, entry in PARAMETER_COVERAGE.items() if entry.passed
)


def validate_assembled_params(params: Mapping[str, object]) -> None:
    official = set(CREATE_DEEP_AGENT_PARAM_NAMES)
    actual = set(params)
    unknown = actual - official
    missing = ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES - actual
    unexpected = actual - ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES
    if unknown or missing or unexpected:
        raise ValueError(
            "Invalid create_deep_agent parameter assembly: "
            f"unknown={sorted(unknown)}, missing={sorted(missing)}, unexpected={sorted(unexpected)}"
        )
