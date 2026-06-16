from __future__ import annotations

from types import SimpleNamespace

from app.agent.coordinator.backends import (
    build_coordinator_backend,
    memories_store_namespace,
    project_store_namespace,
)
from app.agent.coordinator.context import OpenDesignRunContext


def test_build_coordinator_backend_returns_composite_backend() -> None:
    backend = build_coordinator_backend()

    assert backend.__class__.__name__ == "CompositeBackend"


def test_memories_store_namespace_is_user_scoped() -> None:
    runtime = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )

    assert memories_store_namespace(runtime) == ("server-user", "memories")


def test_project_store_namespace_changes_with_project_for_same_user() -> None:
    runtime_a = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )
    runtime_b = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-b"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )

    assert project_store_namespace(runtime_a) == ("server-user", "project-a", "project")
    assert project_store_namespace(runtime_b) == ("server-user", "project-b", "project")


def test_project_store_namespace_supports_mapping_context_when_server_identity_missing() -> None:
    runtime = SimpleNamespace(
        context={"user_id": "user-a"},
        server_info=None,
    )

    assert project_store_namespace(runtime) == ("user-a", "local-project", "project")


def test_server_identity_local_user_still_blocks_context_user_override() -> None:
    runtime = SimpleNamespace(
        context=OpenDesignRunContext(user_id="attacker", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="local-user")),
    )

    assert memories_store_namespace(runtime) == ("local-user", "memories")
    assert project_store_namespace(runtime) == ("local-user", "project-a", "project")
