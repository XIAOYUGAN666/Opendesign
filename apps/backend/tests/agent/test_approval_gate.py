from __future__ import annotations

from dataclasses import replace
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.messages import ToolMessage

from src.agent.approvals.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
)
from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.approvals.types import ActionIdentity
from src.agent.subagents.collaboration.tasks import SampleKey, TurnKey
from src.agent.tools.user_input_contract import ASYNC_TOOL, WAIT_TOOL


class Store:
    def __init__(self, *, fail_put: bool = False) -> None:
        self.values: dict[tuple[tuple[str, ...], str], dict[str, object]] = {}
        self.fail_put = fail_put

    async def aget(self, namespace, key):
        value = self.values.get((namespace, key))
        return None if value is None else SimpleNamespace(value=value)

    async def aput(self, namespace, key, value, **_kwargs):
        if self.fail_put:
            raise OSError("store unavailable")
        self.values[(namespace, key)] = value


def action_and_identity():
    action = ActionNormalizer().normalize(
        {"id": "call-1", "name": "write_file", "args": {"file_path": "/workspace/a", "content": "x"}}
    )
    identity = ActionIdentity(
        logical_run_id=str(uuid4()),
        thread_id=str(uuid4()),
        tool_call_id="call-1",
        workspace_id=str(uuid4()),
        workspace_binding_version=1,
        permission_profile_revision=1,
        normalized_action_hash=action.normalized_action_hash,
    )
    return action, identity


@pytest.mark.asyncio
async def test_claim_precedes_handler_and_a_prior_claim_never_retries() -> None:
    action, identity = action_and_identity()
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    gate = ExecutionGate(ExecutionAttemptRepository(Store()))
    calls = 0

    async def handler():
        nonlocal calls
        calls += 1
        return ToolMessage(content="done", tool_call_id="call-1", name="write_file")

    assert (await gate.dispatch(action=action, identity=identity, permit=permit, handler=handler)).content == "done"
    with pytest.raises(ExecutionGateError) as error:
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=handler)
    assert error.value.category == "EXECUTION_RESULT_UNKNOWN"
    assert calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("name, can_reenter", [(WAIT_TOOL, True), (ASYNC_TOOL, False)])
async def test_reentry_is_limited_to_the_waiting_question(name: str, can_reenter: bool) -> None:
    from uuid import UUID

    action = ActionNormalizer().normalize({
        "id": "call-1", "name": name,
        "args": {"questions": [{"title": "Which grid?"}]},
    })
    _, original = action_and_identity()
    identity = replace(original, normalized_action_hash=action.normalized_action_hash)
    sample = SampleKey(TurnKey(UUID(identity.thread_id), UUID(identity.logical_run_id)), 1)
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)

    class Journal:
        async def admit_tool(self, *_args, **_kwargs):
            return "already_admitted"

    async def handler():
        return ToolMessage(content="answered", tool_call_id="call-1", name=name)

    gate = ExecutionGate(ExecutionAttemptRepository(Store()))
    if can_reenter:
        result = await gate.dispatch(
            action=action, identity=identity, permit=permit, handler=handler,
            collaboration=(Journal(), sample),
        )
        assert result.content == "answered"
    else:
        with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
            await gate.dispatch(
                action=action, identity=identity, permit=permit, handler=handler,
                collaboration=(Journal(), sample),
            )


@pytest.mark.asyncio
async def test_unconfirmed_claim_or_invalid_permit_has_zero_handler_calls() -> None:
    action, identity = action_and_identity()
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    calls = 0

    async def handler():
        nonlocal calls
        calls += 1

    with pytest.raises(ExecutionGateError):
        await ExecutionGate(ExecutionAttemptRepository(Store(fail_put=True))).dispatch(
            action=action, identity=identity, permit=permit, handler=handler
        )
    bad_permit = ExecutionPermit.issue(
        permit_id=uuid4(), identity=replace(identity, tool_call_id="other")
    )
    with pytest.raises(ExecutionGateError) as error:
        await ExecutionGate(ExecutionAttemptRepository(Store())).dispatch(
            action=action, identity=identity, permit=bad_permit, handler=handler
        )
    assert error.value.category == "PERMISSION_PERMIT_INVALID"
    assert calls == 0


@pytest.mark.asyncio
async def test_handler_or_completion_failure_reports_unknown_and_never_retries() -> None:
    action, identity = action_and_identity()
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    calls = 0

    async def exploding_handler():
        nonlocal calls
        calls += 1
        raise RuntimeError("tool failed after dispatch")

    gate = ExecutionGate(ExecutionAttemptRepository(Store()))
    with pytest.raises(ExecutionGateError) as error:
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=exploding_handler)
    assert error.value.category == "EXECUTION_RESULT_UNKNOWN"
    assert calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("crash_at", ["decision", "claim", "handler_result"])
async def test_reconstructed_gate_never_repeats_a_durable_side_effect_claim(crash_at: str) -> None:
    """Fault injection at production Store seams, not a whole-process crash claim."""
    action, identity = action_and_identity()
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    store = Store()
    calls = 0

    class SimulatedCrash(BaseException):
        pass

    class CrashRepository(ExecutionAttemptRepository):
        async def claim(self, **kwargs):
            claimed = await super().claim(**kwargs)
            if crash_at == "claim":
                raise SimulatedCrash
            return claimed

        async def complete(self, **kwargs):
            if crash_at == "handler_result":
                raise SimulatedCrash
            return await super().complete(**kwargs)

    async def handler():
        nonlocal calls
        calls += 1
        return ToolMessage(content="done", tool_call_id="call-1")

    if crash_at != "decision":
        with pytest.raises(SimulatedCrash):
            await ExecutionGate(CrashRepository(store)).dispatch(
                action=action, identity=identity, permit=permit, handler=handler,
            )
    restored = Store()
    restored.values = deepcopy(store.values)
    gate = ExecutionGate(ExecutionAttemptRepository(restored))
    restored_permit = ExecutionPermit.model_validate(permit.model_dump(mode="json"))
    if crash_at == "decision":
        await gate.dispatch(action=action, identity=identity, permit=restored_permit, handler=handler)
    with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
        await gate.dispatch(action=action, identity=identity, permit=restored_permit, handler=handler)
    assert calls == (0 if crash_at == "claim" else 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("prior_state", ["claimed", "completed", "unknown"])
async def test_web_any_existing_attempt_is_not_replayed(prior_state):
    action = ActionNormalizer().normalize({"name": "web_search", "args": {"query": "official docs"}})
    _, original_identity = action_and_identity()
    identity = replace(original_identity, normalized_action_hash=action.normalized_action_hash)
    store = Store()
    repository = ExecutionAttemptRepository(store)
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    await repository.claim(identity=identity, permit_id=permit.permit_id)
    for value in store.values.values():
        value["state"] = prior_state
    calls = 0
    async def handler():
        nonlocal calls
        calls += 1
    with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
        await ExecutionGate(repository).dispatch(action=action, identity=identity, permit=permit, handler=handler)
    assert calls == 0
