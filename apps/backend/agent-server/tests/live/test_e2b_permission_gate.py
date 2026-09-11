"""BILLABLE LIVE TEST: verifies the Phase 4 permit gate against one offline sandbox."""

from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from e2b import AsyncSandbox, SandboxQuery

from app.agent.params.middleware.approval.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.policy import PermissionPolicy
from app.agent.params.middleware.approval.reviewer import ReviewCallInput, review_calls
from app.agent.params.middleware.approval.types import ActionIdentity, NormalizedAction
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile
from app.project_runtime.workspace.sync import WorkspaceSynchronizer


RUN_LIVE = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
HAS_KEY = bool(os.getenv("E2B_API_KEY"))
OWNER = "phase4-permission-gate"
WORKDIR = "/workspace"
if RUN_LIVE and not HAS_KEY:
    raise pytest.UsageError("E2B live explicitly requested but credential is missing")

pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_KEY),
        reason="set RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY to create one billable sandbox",
    ),
]


class Store:
    """The accepted single-process Store surface for this real-handler gate proof."""

    def __init__(self) -> None:
        self.values: dict[tuple[tuple[str, ...], str], dict[str, object]] = {}

    async def aget(self, namespace, key):
        value = self.values.get((namespace, key))
        return None if value is None else SimpleNamespace(value=value)

    async def aput(self, namespace, key, value, **_kwargs) -> None:
        self.values[(namespace, key)] = value


async def _listed_owned_sandboxes(run_id: str):
    paginator = AsyncSandbox.list(
        query=SandboxQuery(metadata={"owner": OWNER, "run_id": run_id}),
        limit=100,
    )
    listed = []
    while paginator.has_next:
        listed.extend(await paginator.next_items())
    return listed


async def _cleanup_owned_sandbox(run_id: str, sandbox: AsyncSandbox | None) -> None:
    if sandbox is not None:
        await sandbox.kill()
    remaining = await _listed_owned_sandboxes(run_id)
    for item in remaining:
        await AsyncSandbox.kill(item.sandbox_id)
    assert not await _listed_owned_sandboxes(run_id)


def _effective(profile: str) -> EffectiveRunContext:
    return EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        project_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        permission_profile=profile,
        permission_profile_revision=1,
        reviewer_route=reviewer_route_for_profile(profile),
    )


def _identity(effective: EffectiveRunContext, action: NormalizedAction, call_id: str) -> ActionIdentity:
    return ActionIdentity(
        logical_run_id=str(effective.logical_run_id),
        thread_id=str(effective.thread_id),
        tool_call_id=call_id,
        project_id=str(effective.project_id),
        workspace_snapshot_id=str(effective.workspace_snapshot_id),
        sandbox_generation=effective.sandbox_generation,
        permission_profile_revision=effective.permission_profile_revision,
        normalized_action_hash=action.normalized_action_hash,
    )


async def _file_absent(sandbox: AsyncSandbox, name: str) -> bool:
    result = await sandbox.commands.run(f"test ! -e {WORKDIR}/{name}")
    return result.exit_code == 0


class _TerminalReviewer:
    def __init__(self, responses: list[object]) -> None:
        self._responses = responses

    async def ainvoke(self, _messages):
        result = self._responses.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


@pytest.mark.asyncio
async def test_live_offline_e2b_permission_gate_has_exactly_once_side_effects() -> None:
    run_id = str(uuid4())
    sandbox: AsyncSandbox | None = None
    try:
        sandbox = await AsyncSandbox.create(
            timeout=300,
            secure=True,
            allow_internet_access=False,
            metadata={"owner": OWNER, "run_id": run_id},
            envs={},
        )
        assert await sandbox.is_running()
        await WorkspaceSynchronizer._clear_workspace(sandbox)
        normalizer = ActionNormalizer()
        policy = PermissionPolicy()
        gate = ExecutionGate(ExecutionAttemptRepository(Store()))
        ask = _effective("ask_user")

        baseline = normalizer.normalize(
            {"id": "baseline", "name": "write_file", "args": {"file_path": f"{WORKDIR}/baseline.txt", "content": "baseline"}}
        )
        assert policy.evaluate(profile="ask_user", action=baseline, effective=ask, matching_grant=None).route == "allow"
        baseline_identity = _identity(ask, baseline, "baseline")
        baseline_calls = 0

        async def baseline_handler():
            nonlocal baseline_calls
            baseline_calls += 1
            return await sandbox.files.write(f"{WORKDIR}/baseline.txt", b"baseline\n")

        baseline_permit = ExecutionPermit.issue(permit_id=uuid4(), identity=baseline_identity)
        await gate.dispatch(action=baseline, identity=baseline_identity, permit=baseline_permit, handler=baseline_handler)
        with pytest.raises(ExecutionGateError):
            await gate.dispatch(action=baseline, identity=baseline_identity, permit=baseline_permit, handler=baseline_handler)
        assert baseline_calls == 1
        assert bytes(await sandbox.files.read(f"{WORKDIR}/baseline.txt", format="bytes")) == b"baseline\n"

        risky = normalizer.normalize(
            {"id": "ask-once", "name": "execute", "args": {"command": f"printf 'once\\n' >> {WORKDIR}/ask-once.txt"}}
        )
        assert policy.evaluate(profile="ask_user", action=risky, effective=ask, matching_grant=None).route == "human"
        assert await _file_absent(sandbox, "ask-once.txt")
        risky_identity = _identity(ask, risky, "ask-once")
        risky_calls = 0

        async def once_handler():
            nonlocal risky_calls
            risky_calls += 1
            return await sandbox.commands.run(f"printf 'once\\n' >> {WORKDIR}/ask-once.txt")

        once = ExecutionPermit.issue(permit_id=uuid4(), identity=risky_identity)
        await gate.dispatch(action=risky, identity=risky_identity, permit=once, handler=once_handler)
        with pytest.raises(ExecutionGateError):
            await gate.dispatch(action=risky, identity=risky_identity, permit=once, handler=once_handler)
        assert risky_calls == 1
        assert bytes(await sandbox.files.read(f"{WORKDIR}/ask-once.txt", format="bytes")) == b"once\n"

        automatic = _effective("auto_review")
        auto_action = normalizer.normalize(
            {"id": "auto", "name": "execute", "args": {"command": f"printf 'auto\\n' >> {WORKDIR}/auto.txt"}}
        )
        assert policy.evaluate(profile="auto_review", action=auto_action, effective=automatic, matching_grant=None).route == "review"
        auto_identity = _identity(automatic, auto_action, "auto")
        auto_calls = 0

        async def auto_handler():
            nonlocal auto_calls
            auto_calls += 1
            return await sandbox.commands.run(f"printf 'auto\\n' >> {WORKDIR}/auto.txt")

        fake_approved = ExecutionPermit.issue(permit_id=uuid4(), identity=auto_identity)
        await gate.dispatch(action=auto_action, identity=auto_identity, permit=fake_approved, handler=auto_handler)
        assert auto_calls == 1
        assert bytes(await sandbox.files.read(f"{WORKDIR}/auto.txt", format="bytes")) == b"auto\n"

        review_input = ReviewCallInput(
            user_intent="Synthetic offline action.",
            project_display_name="Phase 4 synthetic Project",
            normalized_action=auto_action.storage_value(),
            action_identity=auto_identity,
        )
        outcomes = await review_calls(
            [review_input, review_input, review_input],
            reviewer=_TerminalReviewer(
                [
                    {"parsed": {"decision": "deny", "risk_codes": ["SCOPE_MISMATCH"], "reason": "synthetic deny"}},
                    {"parsed": None},
                    TimeoutError(),
                ]
            ),
        )
        assert [outcome.status for outcome in outcomes] == ["denied", "failed", "timed_out"]
        assert await _file_absent(sandbox, "denied.txt")
        assert await _file_absent(sandbox, "failed.txt")
        assert await _file_absent(sandbox, "timeout.txt")
    finally:
        await _cleanup_owned_sandbox(run_id, sandbox)
