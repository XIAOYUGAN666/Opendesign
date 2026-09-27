from __future__ import annotations

import inspect
import platform
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import pytest
from e2b import (
    AsyncSandbox,
    AsyncSandboxPaginator,
    AuthenticationException,
    RateLimitException,
    SandboxNotFoundException,
    SandboxQuery,
    TimeoutException,
)
from pydantic import SecretStr, ValidationError

import app.agent.agent as agent_module
from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.control_api.app import app
from app.permission_profile.types import (
    PROFILE_KEY,
    PROFILE_NAMESPACE,
    ApplicationPermissionProfile,
)
from app.project_runtime.sandbox.repository import (
    LegacySandboxGenerationRecord,
    SANDBOX_MAPPING_NAMESPACE,
    SANDBOX_SCHEMA_VERSION,
)


def _repository_root() -> Path:
    return Path(__file__).resolve().parents[5]


def test_locked_phase5_runtime_versions_and_public_e2b_surface() -> None:
    """Keep Phase 5 on the tested public SDK surface after the skill reload upgrade."""

    assert platform.python_version() == "3.12.10"
    assert {
        "deepagents": version("deepagents"),
        "langchain": version("langchain"),
        "langchain-core": version("langchain-core"),
        "langchain-e2b": version("langchain-e2b"),
        "langgraph": version("langgraph"),
        "langgraph-cli": version("langgraph-cli"),
        "langgraph-sdk": version("langgraph-sdk"),
        "e2b": version("e2b"),
    } == {
        "deepagents": "0.7.18",
        "langchain": "1.4.2",
        "langchain-core": "1.6.4",
        "langchain-e2b": "0.0.6",
        "langgraph": "1.2.11",
        "langgraph-cli": "0.4.31",
        "langgraph-sdk": "0.4.4",
        "e2b": "2.46.4",
    }

    create_parameters = inspect.signature(AsyncSandbox.create).parameters
    assert {"secure", "allow_internet_access", "metadata", "envs"} <= set(
        create_parameters
    )
    assert "query" in inspect.signature(AsyncSandbox.list).parameters
    paginator = AsyncSandbox.list(
        SandboxQuery(metadata={"runtime-owner": "project-sandbox"})
    )
    assert isinstance(paginator, AsyncSandboxPaginator)
    assert inspect.iscoroutinefunction(paginator.next_items)
    assert all(
        callable(getattr(AsyncSandbox, name))
        for name in ("connect", "is_running", "kill", "beta_pause")
    )
    assert not hasattr(AsyncSandbox, "beta_resume")
    assert all(
        exception is not None
        for exception in (
            SandboxNotFoundException,
            TimeoutException,
            AuthenticationException,
            RateLimitException,
        )
    )


def test_phase4_profile_routes_commands_and_admission_order_are_locked() -> None:
    """Phase 5 extends the fixed control surface; it does not rename or bypass it."""

    record = ApplicationPermissionProfile(
        profile="auto_review",
        revision=7,
        schemaVersion=1,
        updatedAt="2026-09-12T00:00:00Z",
    )
    assert PROFILE_NAMESPACE == ("application", "permission-profile")
    assert PROFILE_KEY == "current"
    assert record.storage_value() == {
        "profile": "auto_review",
        "revision": 7,
        "schemaVersion": 1,
        "updatedAt": "2026-09-12T00:00:00Z",
    }

    routes = {
        (route.path, tuple(sorted(route.methods or set())))
        for route in app.routes
        if route.path.startswith("/application/permission-profile")
    }
    assert routes == {
        ("/application/permission-profile", ("GET", "HEAD")),
        ("/application/permission-profile", ("PUT",)),
        ("/application/permission-profile/reset", ("POST",)),
    }

    command_source = (
        _repository_root()
        / "apps"
        / "desktop"
        / "src-tauri"
        / "src"
        / "permission_profile"
        / "commands.rs"
    ).read_text(encoding="utf-8")
    assert [
        "get_application_permission_profile",
        "set_application_permission_profile",
        "reset_application_permission_profile",
    ] == [
        name
        for name in (
            "get_application_permission_profile",
            "set_application_permission_profile",
            "reset_application_permission_profile",
        )
        if f"fn {name}(" in command_source
    ]

    execution_source = inspect.getsource(agent_module.open_project_execution)
    assert execution_source.index(".admit(") < execution_source.index("resolver.resolve")


def test_phase4_offline_legacy_boundary_and_execute_identity_are_locked() -> None:
    """New online support must preserve the v1 migration boundary and offline hash."""

    record = LegacySandboxGenerationRecord(
        schemaVersion=1,
        projectId=uuid4(),
        workspaceBindingVersion=2,
        generation=3,
        sandboxId="provider-private-id",
        networkMode="offline",
        state="running",
        leaseId=uuid4(),
        threadId=uuid4(),
        updatedAt="2026-09-12T00:00:00Z",
    )
    assert SANDBOX_MAPPING_NAMESPACE == ("project-runtime", "sandboxes")
    assert SANDBOX_SCHEMA_VERSION == 3
    assert record.sandbox_id == SecretStr("provider-private-id")
    assert record.network_mode == "offline"
    assert record.storage_value()["networkMode"] == "offline"
    with pytest.raises(ValidationError):
        LegacySandboxGenerationRecord.model_validate(
            {
                **record.storage_value(),
                "networkMode": "online",
            }
        )

    action = ActionNormalizer().normalize(
        {
            "id": "phase5-characterization",
            "name": "execute",
            "args": {"command": "echo phase5", "timeout": 5},
        }
    )
    assert action.storage_value() == {
        "schemaVersion": 1,
        "kind": "execute",
        "toolName": "execute",
        "normalizedPayload": {
            "commandSha256": (
                "fa0bce4ed8496a7c3bb1bcd1cf5e3bed859b5a043cd4e12b517671760eed73c3"
            ),
            "timeout": 5,
            "network": "offline",
        },
        "normalizedActionHash": (
            "78ad845dee7cb227f797a692cef94b7f30dab0ea3e4f39333073da0d012027e6"
        ),
        "risk": "destructive",
        "toolIdentity": None,
    }


def test_phase4_production_code_has_no_network_mutation_or_host_fallback() -> None:
    """Phase 5 may rotate E2B generations, never mutate a live sandbox or use host code."""

    application_source = "\n".join(
        source.read_text(encoding="utf-8")
        for source in sorted((_repository_root() / "apps" / "backend" / "agent-server" / "app").rglob("*.py"))
    )
    assert ".update_network(" not in application_source
    assert "Local" + "ShellBackend" not in application_source
    assert set(AgentRuntimeContext.model_fields) == {
        "model",
        "reasoning_effort",
        "web_search_enabled",
        "user_time_zone",
    }
