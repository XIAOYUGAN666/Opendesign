from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from src.agent.permission_profile.composition import create_application_permission_profile_composition
from src.agent.permission_profile.repository import PermissionProfileError, PermissionProfileRepository
from src.agent.permission_profile.rules import FolderRuleInput
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.workspace.thread_binding import ThreadBinding


async def test_logical_run_freezes_the_profile_and_rules_across_another_window_and_restart():
    store = InMemoryStore()
    service = create_application_permission_profile_composition().service(PermissionProfileRepository(store))
    thread, turn, workspace = uuid4(), uuid4(), uuid4()
    binding = ThreadBinding(workspace, 3)
    await service.set_thread_profile(thread, "auto_review", 0)
    first_rules = await service.update_rules(
        binding, 0, add=FolderRuleInput(kind="write", path="output", decision="allow"),
    )
    first = await service.resolve_for_run(thread, turn, binding)
    assert first.rules_revision == 1
    assert first.rules == first_rules.rules

    await service.set_thread_profile(thread, "full_access", 1)
    removed = await service.update_rules(binding, 1, remove=first_rules.rules[0].id)
    assert removed.revision == 2

    restarted = create_application_permission_profile_composition().service(PermissionProfileRepository(store))
    assert await restarted.resolve_for_run(thread, turn, binding) == first
    new = await restarted.resolve_for_run(thread, uuid4(), binding)
    assert new.permission_profile == "full_access"
    assert new.rules_revision == 2
    assert not new.rules

    with pytest.raises(PermissionProfileError, match="PERMISSION_BINDING_CONFLICT"):
        await restarted.resolve_for_run(thread, turn, ThreadBinding(workspace, 4))
    assert not (await restarted.get_rules(ThreadBinding(workspace, 4))).rules


def test_effective_context_checkpoint_exposes_only_current_public_authority_facts():
    effective = EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=2, permission_profile="auto_review",
        permission_profile_revision=7, reviewer_route="automatic",
        web_access_enabled=False, rules_revision=5,
    )
    wire = effective.storage_value()
    assert set(wire) == {
        "schemaVersion", "webAccessEnabled", "threadId", "logicalRunId",
        "workspaceId", "workspaceBindingVersion", "rulesRevision",
        "permissionProfile", "permissionProfileRevision", "reviewerRoute",
    }
    assert EffectiveRunContext.model_validate(wire) == effective
