"""Registry ownership tests; no Provider/engineering or native-secret proof."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import (
    HostSnapshotV2,
    InstalledPluginPublicationV1,
    MaintenanceCompletionV1,
    MaintenanceRequestV1,
)
from tests.agent.test_plugin_contract_schema import publication, snapshot


async def ready_registry(*, clock=None, state="idle"):
    registry = PluginRegistry(**({"clock": clock} if clock else {}))
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    payload = snapshot()
    payload["executionObservations"][0]["state"] = state
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    await registry.attached(initial.hostGeneration, 1, initial.connectors[0], object())
    return registry, initial


def maintenance(registry, descriptor):
    return MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=registry.resource(descriptor),
        expectedRevision=registry.revision,
        action="verify",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["idle", "running", "unknown"])
@pytest.mark.parametrize("age", [0, 5000])
async def test_same_sequence_can_withdraw_execution_proof_without_renewing_it(state, age):
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0], state=state)
    original = initial.executionObservations[0]
    key = registry.resource_key(original.resource)
    deadline = registry._observations[key][1]
    now[0] = 1.0
    withdrawn = original.model_copy(update={"state": "unverifiable", "ageMilliseconds": age})
    replacement = initial.model_copy(update={"revision": 2, "executionObservations": [withdrawn]})
    await registry.replace(replacement)
    await registry.require_snapshot_receipt(replacement)
    assert registry._observations[key][0] == withdrawn
    assert registry._observations[key][1] <= deadline
    assert not registry._resource_idle(key)
    request = maintenance(registry, initial.connectors[0])
    assert (await registry.begin_maintenance(request)).status == "unverifiable"

    # Neither a lower sequence nor a same-sequence idle can restore authority.
    for sequence in [original.sequence - 1, original.sequence]:
        restored = original.model_copy(update={"sequence": sequence, "state": "idle"})
        with pytest.raises(PluginRuntimeError, match="staleExecutionObservation"):
            await registry.replace(initial.model_copy(update={
                "revision": 3, "executionObservations": [restored],
            }))
        assert registry.revision == 2
        assert registry._observations[key][0] == withdrawn
        await registry.require_snapshot_receipt(replacement)

    fresh = original.model_copy(update={"sequence": original.sequence + 1, "state": "idle"})
    await registry.replace(initial.model_copy(update={"revision": 3, "executionObservations": [fresh]}))
    assert registry._resource_idle(key)


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["running", "unknown"])
async def test_same_sequence_cannot_claim_a_different_provider_state(state):
    registry, initial = await ready_registry()
    changed = initial.executionObservations[0].model_copy(update={"state": state})
    with pytest.raises(PluginRuntimeError, match="staleExecutionObservation"):
        await registry.replace(initial.model_copy(update={"revision": 2, "executionObservations": [changed]}))
    assert registry.revision == 1
    await registry.require_snapshot_receipt(initial)


async def cold_configuration_registry(now, *, effective_revision=1):
    registry = PluginRegistry(clock=lambda: now[0])
    old = publication()
    old["resourceRevision"] = effective_revision
    old["configuration"]["effectiveResourceRevision"] = effective_revision
    old["secretRevision"] = 0
    old["configuration"]["secretSlots"][0].update(
        revision=0, configured=False, status="missingSecret"
    )
    published = InstalledPluginPublicationV1.model_validate(old)
    await registry.publish(published)
    payload = snapshot()
    payload["connectors"] = []
    payload["installations"][0]["resource"] = registry.resource(published).model_dump()
    payload["executionObservations"][0]["resource"] = registry.resource(published).model_dump()
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=str(uuid4()), resource=initial.installations[0].resource,
        expectedRevision=1, action="configure",
    )
    return registry, initial, request


async def cold_configuration_replacement(registry, initial):
    desired = publication()
    desired.update(configurationRevision=2, resourceRevision=2, secretRevision=1)
    desired["configuration"].update(revision=2, effectiveResourceRevision=2)
    published = InstalledPluginPublicationV1.model_validate(desired)
    await registry.publish(published)
    return initial.model_copy(update={
        "revision": 2,
        "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(published)})],
        "executionObservations": [initial.executionObservations[0].model_copy(update={"sequence": 2})],
    })


@pytest.mark.asyncio
async def test_cold_completion_after_idle_expiry_refreshes_only_original_grant():
    now = [0.0]
    registry, initial, request = await cold_configuration_registry(now)
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    await registry.replace(replacement)
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    now[0] = 6.0
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(completion)
    # A normal inventory-only publication renews Host liveness, never idle proof.
    await registry.replace(replacement.model_copy(update={
        "revision": 3, "executionObservations": [],
    }))
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(completion)
    refreshed = replacement.model_copy(update={
        "revision": 4,
        "executionObservations": [replacement.executionObservations[0].model_copy(
            update={"sequence": 3, "ageMilliseconds": 0},
        )],
    })
    await registry.replace(refreshed)
    assert (await registry.finish_maintenance(completion)).status == "granted"
    assert not registry._maintenance and not registry._known and not registry._scopes
    # Neither the accepted frame nor its old grant survives as new authority.
    with pytest.raises(PluginRuntimeError, match="unknownExecutionResource"):
        await registry.replace(refreshed.model_copy(update={"revision": 5}))


@pytest.mark.asyncio
async def test_cold_completed_receipt_after_lease_expiry_uses_inventory_only_recovery():
    now = [0.0]
    registry, initial, request = await cold_configuration_registry(now)
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    await registry.replace(replacement)
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    original = await registry.finish_maintenance(completion)
    now[0] = 31.0
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await registry.finish_maintenance(completion)
    await registry.replace(replacement.model_copy(update={
        "revision": 3, "executionObservations": [],
    }))
    assert await registry.finish_maintenance(completion) == original
    assert not registry._maintenance and not registry._known and not registry._scopes
    competing = request.model_copy(update={"operationId": str(uuid4()), "expectedRevision": 3})
    assert (await registry.begin_maintenance(competing)).status == "unverifiable"
    with pytest.raises(PluginRuntimeError, match="unknownExecutionResource"):
        await registry.replace(replacement.model_copy(update={"revision": 4}))


@pytest.mark.asyncio
async def test_refused_rfem_completion_keeps_fence_while_rhino_attachment_advances():
    # Synthetic declarations exercise the production registry, not either
    # vendor's actual tool schema, credentials or engineering readiness.
    now = [0.0]
    registry = PluginRegistry(clock=lambda: now[0])
    rfem = InstalledPluginPublicationV1.model_validate(publication())
    rhino_payload = publication()
    rhino_payload["identity"]["packageId"] = "rhino"
    rhino_payload["configuration"]["packageId"] = "rhino"
    rhino_payload["configuration"]["secretSlots"][0]["componentId"] = "rhino"
    rhino = InstalledPluginPublicationV1.model_validate(rhino_payload)
    await registry.publish(rfem)
    await registry.publish(rhino)
    payload = snapshot()
    rhino_connector = dict(payload["connectors"][0])
    rhino_connector.update(
        identity=rhino.identity.model_dump(),
        connectorInstanceId="ci_" + "f" * 32,
        url="http://127.0.0.1:45824/mcp",
    )
    payload["connectors"].append(rhino_connector)
    payload["installations"].append({
        "resource": registry.resource(rhino).model_dump(),
        "enabled": True, "generation": 1,
    })
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = maintenance(registry, initial.connectors[0])
    assert (await registry.begin_maintenance(request)).status == "granted"
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    now[0] = 6.0
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(completion)
    key = registry.resource_key(request.resource)
    grant = registry._maintenance[key]
    observation = registry._observations[key]
    replacement = initial.model_copy(update={
        "revision": 2, "connectors": [initial.connectors[1]],
        "executionObservations": [],
    })
    await registry.replace(replacement)
    await registry.attached(initial.hostGeneration, 2, initial.connectors[1], object())
    assert await registry.eligible() == (initial.connectors[1],)
    assert registry._maintenance[key] == grant
    assert registry._observations[key] == observation
    assert key in registry._inventory
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(completion)
    host, revision, previews = await registry.capture_candidates()
    with pytest.raises(PluginRuntimeError, match="resourceInMaintenance"):
        await registry.pin_inputs("thread", "scope", host, revision, (), expected_previews=previews)
    assert "scope" not in registry._scopes
    disabled = replacement.model_copy(update={
        "revision": 3,
        "installations": [
            initial.installations[0].model_copy(update={"enabled": False}),
            initial.installations[1],
        ],
    })
    await registry.replace(disabled)
    host, revision, previews = await registry.capture_candidates()
    await registry.pin_inputs("thread", "independent", host, revision, (), expected_previews=previews)
    assert registry._scope_assets["independent"] == (registry.resource(rhino),)
    assert registry._maintenance[key] == grant
    await registry.release_scope("independent")
    fresh = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(disabled.model_copy(update={
        "revision": 4, "executionObservations": [fresh],
    }))
    assert (await registry.finish_maintenance(completion)).status == "granted"
    assert key not in registry._maintenance


@pytest.mark.asyncio
async def test_cold_configuration_settles_original_grant_after_desired_resource_changes():
    registry, initial, request = await cold_configuration_registry([0.0])
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    await registry.replace(replacement)
    assert not registry._known and not registry._attachments
    competing = request.model_copy(update={"operationId": str(uuid4()), "expectedRevision": 2})
    assert (await registry.begin_maintenance(competing)).status == "busy"
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    assert (await registry.finish_maintenance(completion)).status == "granted"
    # Exact ACK retries are receipts; neither old nor new desired resource gains a grant.
    assert (await registry.finish_maintenance(completion)).status == "granted"
    assert (await registry.begin_maintenance(competing)).status == "unverifiable"
    desired_request = competing.model_copy(update={"resource": replacement.installations[0].resource})
    assert (await registry.begin_maintenance(desired_request)).status == "unverifiable"
    with pytest.raises(PluginRuntimeError, match="unknownExecutionResource"):
        await registry.replace(replacement.model_copy(update={"revision": 3}))


@pytest.mark.asyncio
@pytest.mark.parametrize("unsafe,error", [
    ("noGrant", "unknownExecutionResource"),
    ("foreignHost", "unknownExecutionResource"),
    ("unknownResource", "unknownExecutionResource"),
    ("generation", "generationChanged"),
    ("olderSequence", "staleExecutionObservation"),
])
async def test_cold_configuration_observation_cannot_create_its_own_anchor(unsafe, error):
    registry, initial, request = await cold_configuration_registry([0.0])
    if unsafe != "noGrant":
        assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    terminal = replacement.executionObservations[0]
    if unsafe == "foreignHost":
        replacement = replacement.model_copy(update={"hostGeneration": str(uuid4())})
    elif unsafe == "unknownResource":
        terminal = terminal.model_copy(update={"resource": terminal.resource.model_copy(update={"resourceRevision": 3})})
    elif unsafe == "generation":
        terminal = terminal.model_copy(update={"generation": 2})
    elif unsafe == "olderSequence":
        terminal = terminal.model_copy(update={"sequence": 0})
    replacement = replacement.model_copy(update={"executionObservations": [terminal]})
    with pytest.raises(PluginRuntimeError, match=error):
        await registry.replace(replacement)
    assert registry.revision == 1


@pytest.mark.asyncio
async def test_cold_configuration_unprepared_resource_is_not_a_settlement_anchor():
    registry, initial, request = await cold_configuration_registry([0.0], effective_revision=0)
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    with pytest.raises(PluginRuntimeError, match="unknownExecutionResource"):
        await registry.replace(replacement)
    assert registry.revision == 1


@pytest.mark.asyncio
async def test_cold_configuration_effective_revision_cannot_exceed_saved_configuration():
    registry, initial, request = await cold_configuration_registry([0.0], effective_revision=2)
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    with pytest.raises(PluginRuntimeError, match="unknownExecutionResource"):
        await registry.replace(replacement)
    assert registry.revision == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("unsafe", ["staleSameSequence", "unknown", "requiredSequence", "requiredGeneration"])
async def test_cold_configuration_completion_requires_fresh_terminal_proof(unsafe):
    now = [0.0]
    registry, initial, request = await cold_configuration_registry(now)
    assert (await registry.begin_maintenance(request)).status == "granted"
    replacement = await cold_configuration_replacement(registry, initial)
    terminal = replacement.executionObservations[0]
    if unsafe == "staleSameSequence":
        now[0] = 5.0
        terminal = terminal.model_copy(update={"sequence": 1})
    elif unsafe == "unknown":
        terminal = terminal.model_copy(update={"state": "unknown"})
    else:
        registry._required_observations[registry.resource_key(request.resource)] = {
            1 if unsafe == "requiredSequence" else 2: 2,
        }
    await registry.replace(replacement.model_copy(update={"executionObservations": [terminal]}))
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(MaintenanceCompletionV1(**request.model_dump(), observed="completed"))


@pytest.mark.asyncio
async def test_expired_v2_replacement_restores_exact_attachment_without_losing_protection():
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    value = initial.connectors[0]
    resource = registry.resource(value)
    key = registry.resource_key(resource)
    entry = registry._known[key]
    catalog = entry.catalog
    preview = await registry.preview(resource.identity.packageId)
    await registry.pin_inputs(uuid4(), "ps_lease", initial.hostGeneration, 1,
        (SimpleNamespace(descriptor=value, preview=preview),), expected_previews=(preview,))
    # A pre-existing owner must survive recovery, along with blocked/unknown state.
    request = maintenance(registry, value)
    registry._maintenance[key] = (request, initial.hostGeneration, False)
    registry._blocked_resources.add(key)
    registry._required_observations[key] = {1: 1}
    unknown = initial.executionObservations[0].model_copy(update={"state": "unknown", "sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "executionObservations": [unknown]}))
    observation = registry._observations[key]
    now[0] = 30.0
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await registry.renew(initial.hostGeneration, 2)
    await registry.replace(initial.model_copy(update={"revision": 3, "executionObservations": [unknown]}))
    assert registry._attachments[value.connectorInstanceId] is entry
    assert registry._known[key] is entry
    assert entry.catalog is catalog and entry.status == "attached"
    assert registry._scopes["ps_lease"][1][0] is entry
    assert registry._scope_assets["ps_lease"] == (resource,)
    assert registry._maintenance[key][0] is request
    assert key in registry._blocked_resources
    assert registry._required_observations[key] == {1: 1}
    assert registry._observations[key] == observation
    assert not registry._resource_idle(key)
    assert registry.expires_at == 60.0


@pytest.mark.asyncio
async def test_expired_v2_replacement_requires_fresh_idle_proof_for_maintenance():
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    value = initial.connectors[0]
    key = registry.resource_key(registry.resource(value))
    now[0] = 30.0
    await registry.replace(initial.model_copy(update={"revision": 2}))
    assert registry._observations[key][1] == 5.0
    assert (await registry.begin_maintenance(maintenance(registry, value))).status == "unverifiable"
    fresh = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 3, "executionObservations": [fresh]}))
    assert (await registry.begin_maintenance(maintenance(registry, value))).status == "granted"


@pytest.mark.asyncio
@pytest.mark.parametrize("unsafe", ["port", "bearer", "software", "generation", "resource",
    "configuration", "secret", "revoked", "draining", "host", "revision", "retiredHost"])
async def test_expired_v2_replacement_rejects_changed_authority(unsafe):
    from pydantic import SecretStr

    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    value = initial.connectors[0]
    entry = registry._attachments[value.connectorInstanceId]
    changes = {"port": {"url": "http://127.0.0.1:45824/mcp"},
        "bearer": {"bearerToken": SecretStr("y" * 64)},
        "software": {"softwareIdentity": "si_" + "f" * 32},
        "generation": {"generation": 0}, "resource": {"resourceRevision": 2},
        "configuration": {"configurationRevision": 2}, "secret": {"secretRevision": 2}}
    replacement = initial.model_copy(update={"revision": 2,
        "connectors": [value.model_copy(update=changes.get(unsafe, {}))]})
    if unsafe in {"resource", "configuration", "secret"}:
        desired = publication()
        desired.update(changes[unsafe])
        if unsafe == "resource":
            desired["configuration"].update(effectiveResourceRevision=2)
        elif unsafe == "configuration":
            desired["configuration"].update(revision=2)
        published = InstalledPluginPublicationV1.model_validate(desired)
        await registry.publish(published)
        replacement = replacement.model_copy(update={
            "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(published)})],
            "executionObservations": [],
        })
    if unsafe in {"revoked", "draining"}:
        setattr(entry, unsafe, True)
    elif unsafe == "host":
        replacement = replacement.model_copy(update={"hostGeneration": str(uuid4())})
    elif unsafe == "revision":
        replacement = replacement.model_copy(update={"revision": 1})
    elif unsafe == "retiredHost":
        registry._retired_hosts.add(initial.hostGeneration)
    now[0] = 30.0
    error = {"revision": "staleRevision", "retiredHost": "hostRevoked"}.get(unsafe, "generationChanged")
    with pytest.raises(PluginRuntimeError, match=error):
        await registry.replace(replacement)
    assert registry.revision == 1 and registry.expires_at == 30.0
    assert registry._attachments[value.connectorInstanceId] is entry


@pytest.mark.asyncio
async def test_expired_v1_replacement_still_requires_new_generation():
    from tests.agent.test_plugin_registry import snapshot as v1_snapshot

    now = [0.0]
    registry = PluginRegistry(clock=lambda: now[0])
    initial = v1_snapshot()
    await registry.replace(initial)
    now[0] = 30.0
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await registry.replace(initial.model_copy(update={"revision": 2}))


@pytest.mark.asyncio
async def test_background_unknown_stays_busy():
    registry, initial = await ready_registry(state="unknown")
    request = maintenance(registry, initial.connectors[0])
    assert (await registry.begin_maintenance(request)).status == "unverifiable"


@pytest.mark.asyncio
async def test_uninstall_accepts_fresh_exact_terminal_observation_after_slow_asset_removal():
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    now[0] = 6.0
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [], "executionObservations": [terminal]}))
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    assert (await registry.finish_maintenance(completion)).status == "granted"


@pytest.mark.asyncio
@pytest.mark.parametrize("changed,value", [("pluginVersion", "0.2.0"),
    ("artifactVariantId", "windows-arm64"), ("providerBuildId", "sha256:" + "f" * 64),
    ("toolCatalogDigest", "sha256:" + "f" * 64), ("resourceRevision", 2)])
async def test_uninstall_grant_cannot_remove_a_different_release_or_effective_resource(changed, value):
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    desired = publication()
    desired[changed] = value
    if changed == "toolCatalogDigest":
        from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
        from mcp.types import Tool

        desired["tools"][0]["name"] = "different_engineering_tool"
        desired[changed] = canonical_digest({"normalizationVersion": 1,
            "tools": normalize_tools([Tool.model_validate(tool) for tool in desired["tools"]])})
    if changed == "resourceRevision":
        desired["configuration"].update(effectiveResourceRevision=2, revision=2)
        desired["configurationRevision"] = 2
    published = InstalledPluginPublicationV1.model_validate(desired)
    await registry.publish(published)
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(published)})],
        "executionObservations": [terminal]}))
    with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
        await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [],
            "installations": [], "executionObservations": [terminal.model_copy(update={"sequence": 3})]}))
    assert registry.revision == 2


@pytest.mark.asyncio
async def test_active_begin_ack_retry_does_not_reauthorize_an_unknown_resource():
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(initial.model_copy(update={"revision": 2,
        "executionObservations": [initial.executionObservations[0].model_copy(update={"sequence": 2, "state": "unknown"})]}))
    assert (await registry.begin_maintenance(request)).status == "unverifiable"
    assert registry.resource_key(request.resource) in registry._maintenance


@pytest.mark.asyncio
async def test_maintenance_rejects_unknown_retired_resource_even_when_current_resource_is_idle():
    registry, initial = await ready_registry()
    desired = publication()
    desired.update(configurationRevision=2, resourceRevision=2)
    desired["configuration"].update(revision=2, effectiveResourceRevision=2)
    published = InstalledPluginPublicationV1.model_validate(desired)
    await registry.publish(published)
    current = initial.connectors[0].model_copy(update={"configurationRevision": 2, "resourceRevision": 2, "generation": 2})
    resource = registry.resource(current)
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [current],
        "installations": [initial.installations[0].model_copy(update={"resource": resource, "generation": 2})],
        "executionObservations": [initial.executionObservations[0].model_copy(update={"sequence": 2, "state": "unknown"}),
            initial.executionObservations[0].model_copy(update={"resource": resource, "generation": 2})]}))
    request = maintenance(registry, current).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "unverifiable"


@pytest.mark.asyncio
async def test_uninstall_settles_actual_resource_when_saved_configuration_is_pending():
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    desired = publication()
    desired["configurationRevision"] = 2
    desired["configuration"]["revision"] = 2
    desired["configuration"]["pendingApply"] = True
    published = InstalledPluginPublicationV1.model_validate(desired)
    await registry.publish(published)
    resource = registry.resource(published)
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2,
        "installations": [initial.installations[0].model_copy(update={"resource": resource})],
        "executionObservations": [terminal]}))
    uninstall = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(uninstall)).status == "granted"
    now[0] = 6.0
    await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [],
        "installations": [], "executionObservations": [terminal.model_copy(update={"sequence": 3})]}))
    completion = MaintenanceCompletionV1(**uninstall.model_dump(), observed="completed")
    assert (await registry.finish_maintenance(completion)).status == "granted"
    assert not registry._known


@pytest.mark.asyncio
@pytest.mark.parametrize("configured", [True, False])
async def test_uninstall_settles_old_resource_after_pending_key_replace_or_delete(configured):
    registry, initial = await ready_registry()
    desired = publication()
    desired.update(configurationRevision=2, secretRevision=2)
    desired["configuration"].update(revision=2, pendingApply=True)
    desired["configuration"]["secretSlots"][0].update(
        revision=2, configured=configured,
        status="storedUnverified" if configured else "missingSecret",
    )
    published = InstalledPluginPublicationV1.model_validate(desired)
    await registry.publish(published)
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2,
        "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(published)})],
        "executionObservations": [terminal]}))
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [],
        "installations": [], "executionObservations": [terminal.model_copy(update={"sequence": 3})]}))
    assert (await registry.finish_maintenance(MaintenanceCompletionV1(
        **request.model_dump(), observed="completed"))).status == "granted"
    assert not registry._known


@pytest.mark.asyncio
async def test_uninstall_cannot_settle_a_future_secret_revision():
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    desired = InstalledPluginPublicationV1.model_validate({**publication(), "secretRevision": 0})
    await registry.publish(desired)
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(desired)})],
        "executionObservations": [terminal]}))
    with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
        await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [],
            "installations": [], "executionObservations": [terminal.model_copy(update={"sequence": 3})]}))
    assert registry.revision == 2


async def never_started_update_registry():
    registry = PluginRegistry()
    old = publication()
    old.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    old["configuration"].update(revision=0, effectiveResourceRevision=0)
    published = InstalledPluginPublicationV1.model_validate(old)
    await registry.publish(published)
    initial = HostSnapshotV2.model_validate({**snapshot(), "connectors": [], "executionObservations": [],
        "installations": [{"resource": registry.resource(published).model_dump(), "generation": 0, "enabled": True}]})
    await registry.replace(initial)
    request = MaintenanceRequestV1(operationId=str(uuid4()), resource=initial.installations[0].resource,
        expectedRevision=1, action="update")
    assert (await registry.begin_maintenance(request)).status == "granted"
    return registry, initial, request, old


@pytest.mark.asyncio
async def test_never_started_update_finishes_after_new_release_metadata_without_fake_idle():
    registry, initial, request, old = await never_started_update_registry()
    updated = InstalledPluginPublicationV1.model_validate({**old, "pluginVersion": "0.2.0",
        "providerBuildId": "sha256:" + "b" * 64})
    await registry.publish(updated)
    await registry.replace(initial.model_copy(update={"revision": 2,
        "installations": [initial.installations[0].model_copy(update={"resource": registry.resource(updated)})]}))
    assert (await registry.finish_maintenance(MaintenanceCompletionV1(
        **request.model_dump(), observed="completed"))).status == "granted"
    assert not registry._known and not registry._observations and not registry._required_observations


@pytest.mark.asyncio
@pytest.mark.parametrize("unsafe", ["generation", "effective", "configuration", "secret", "observation", "required", "scope", "host", "expired", "publication"])
async def test_never_started_update_cannot_settle_after_resource_or_authority_changes(unsafe):
    registry, initial, request, old = await never_started_update_registry()
    updated = {**old, "pluginVersion": "0.2.0"}
    if unsafe == "effective":
        updated = {**updated, "configurationRevision": 1, "resourceRevision": 1,
            "configuration": {**old["configuration"], "revision": 1, "effectiveResourceRevision": 1}}
    elif unsafe == "configuration":
        updated = {**updated, "configurationRevision": 1,
            "configuration": {**old["configuration"], "revision": 1}}
    elif unsafe == "secret":
        updated["secretRevision"] = 1
    published = InstalledPluginPublicationV1.model_validate(updated)
    await registry.publish(published)
    resource = registry.resource(published)
    generation = 1 if unsafe in {"generation", "observation"} else 0
    observations = [{"resource": resource.model_dump(), "generation": 1, "sequence": 0,
        "state": "unknown", "ageMilliseconds": 0}] if unsafe == "observation" else []
    await registry.replace(HostSnapshotV2.model_validate({**initial.model_dump(), "revision": 2,
        "installations": [{"resource": resource.model_dump(), "generation": generation, "enabled": True}],
        "executionObservations": observations}))
    if unsafe == "required":
        registry._required_observations[registry.resource_key(resource)] = {1: 0}
    elif unsafe == "scope":
        registry._scopes["test-only-scope"] = (str(uuid4()), (SimpleNamespace(descriptor=SimpleNamespace(identity=resource.identity)),))
    elif unsafe == "host":
        registry.host_generation = str(uuid4())
    elif unsafe == "expired":
        registry.expires_at = 0
    elif unsafe == "publication":
        await registry.publish(InstalledPluginPublicationV1.model_validate({**updated, "pluginVersion": "0.3.0"}))
    with pytest.raises(PluginRuntimeError):
        await registry.finish_maintenance(MaintenanceCompletionV1(**request.model_dump(), observed="completed"))
    assert registry.resource_key(request.resource) in registry._maintenance


@pytest.mark.asyncio
@pytest.mark.parametrize("sequence,state", [(1, "idle"), (2, "unknown"), (2, "running")])
async def test_uninstall_rejects_replayed_or_unsafe_terminal_observation(sequence, state):
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    now[0] = 6.0
    observation = initial.executionObservations[0].model_copy(update={"sequence": sequence, "state": state})
    with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
        await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
            "installations": [], "executionObservations": [observation]}))
    assert registry.revision == 1


@pytest.mark.asyncio
async def test_new_release_bootstrap_accepts_only_settled_idle_retired_history():
    registry, initial = await ready_registry()
    old = initial.connectors[0]
    update = maintenance(registry, old).model_copy(update={"action": "update"})
    assert (await registry.begin_maintenance(update)).status == "granted"
    next_publication = publication()
    next_publication["pluginVersion"] = "0.2.0"
    await registry.publish(InstalledPluginPublicationV1.model_validate(next_publication))
    new_resource = registry.resource(InstalledPluginPublicationV1.model_validate(next_publication))
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"resource": new_resource, "generation": 1})],
        "executionObservations": [terminal]}))
    assert registry._known[registry.resource_key(registry.resource(old))].revoked
    await registry.finish_maintenance(MaintenanceCompletionV1(**update.model_dump(), observed="completed"))
    first = MaintenanceRequestV1(operationId=str(uuid4()), resource=new_resource,
        expectedRevision=2, action="configure")
    assert (await registry.begin_maintenance(first)).status == "granted"
    candidate = old.model_copy(update={"pluginVersion": "0.2.0", "generation": 2})
    pending = initial.executionObservations[0].model_copy(update={"resource": new_resource,
        "generation": 2, "sequence": 0, "state": "unknown"})
    await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [candidate],
        "installations": [initial.installations[0].model_copy(update={"resource": new_resource, "generation": 2})],
        "executionObservations": [terminal.model_copy(update={"sequence": 3}), pending]}))
    assert (await registry.finish_maintenance(MaintenanceCompletionV1(**first.model_dump(), observed="completed"))).status == "granted"
    assert (await registry.begin_maintenance(first.model_copy(update={"operationId": str(uuid4()),
        "expectedRevision": 3, "action": "verify"}))).status == "unverifiable"


@pytest.mark.asyncio
@pytest.mark.parametrize("sequence,state", [(3, "idle"), (2, "idle"), (3, "unknown"), (3, "running")])
async def test_updated_but_unstarted_release_can_be_uninstalled_with_fresh_retired_proof(sequence, state):
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    update = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "update"})
    assert (await registry.begin_maintenance(update)).status == "granted"
    published = InstalledPluginPublicationV1.model_validate({**publication(), "pluginVersion": "0.2.0"})
    await registry.publish(published)
    resource = registry.resource(published)
    terminal = initial.executionObservations[0].model_copy(update={"sequence": 2})
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"resource": resource, "generation": 1})],
        "executionObservations": [terminal]}))
    await registry.finish_maintenance(MaintenanceCompletionV1(**update.model_dump(), observed="completed"))
    uninstall = MaintenanceRequestV1(operationId=str(uuid4()), resource=resource,
        expectedRevision=2, action="uninstall")
    assert (await registry.begin_maintenance(uninstall)).status == "granted"
    now[0] = 6.0
    removal = initial.model_copy(update={"revision": 3, "connectors": [],
        "installations": [], "executionObservations": [terminal.model_copy(update={"sequence": sequence, "state": state})]})
    if sequence != 3 or state != "idle":
        with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
            await registry.replace(removal)
        assert registry.revision == 2
        return
    await registry.replace(removal)
    assert (await registry.finish_maintenance(MaintenanceCompletionV1(
        **uninstall.model_dump(), observed="completed"))).status == "granted"


@pytest.mark.asyncio
@pytest.mark.parametrize("unsafe", ["unknown", "expired", "inFlight", "unrevoked", "scope", "counter"])
async def test_new_release_bootstrap_preserves_every_unsettled_old_resource(unsafe):
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    old = initial.connectors[0]
    update = maintenance(registry, old).model_copy(update={"action": "update"})
    assert (await registry.begin_maintenance(update)).status == "granted"
    next_publication = publication()
    next_publication["pluginVersion"] = "0.2.0"
    published = InstalledPluginPublicationV1.model_validate(next_publication)
    await registry.publish(published)
    new_resource = registry.resource(published)
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"resource": new_resource, "generation": 1})],
        "executionObservations": [initial.executionObservations[0].model_copy(update={"sequence": 2})]}))
    await registry.finish_maintenance(MaintenanceCompletionV1(**update.model_dump(), observed="completed"))
    key = registry.resource_key(registry.resource(old))
    entry = registry._known[key]
    if unsafe == "unknown":
        observed, deadline = registry._observations[key]
        registry._observations[key] = (observed.model_copy(update={"state": "unknown"}), deadline)
    elif unsafe == "expired":
        now[0] = 6.0
    elif unsafe == "inFlight":
        entry.in_flight = 1
    elif unsafe == "unrevoked":
        entry.revoked = False
    elif unsafe == "scope":
        registry._scopes["ps_old"] = (str(uuid4()), (entry,))
    else:
        registry._inventory[registry.resource_key(new_resource)] = initial.installations[0].model_copy(
            update={"resource": new_resource, "generation": 2})
    first = MaintenanceRequestV1(operationId=str(uuid4()), resource=new_resource,
        expectedRevision=2, action="configure")
    assert (await registry.begin_maintenance(first)).status != "granted"


@pytest.mark.asyncio
async def test_settled_uninstall_retires_old_transport_before_same_version_reinstall():
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": [],
        "installations": [], "executionObservations": []}))
    await registry.finish_maintenance(MaintenanceCompletionV1(**request.model_dump(), observed="completed"))
    assert not registry._known
    assert not registry._observations
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    await registry.replace(initial.model_copy(update={"revision": 3, "connectors": [],
        "installations": [initial.installations[0].model_copy(update={"generation": 0})],
        "executionObservations": []}))
    first = MaintenanceRequestV1(operationId=str(uuid4()), resource=request.resource,
        expectedRevision=3, action="configure")
    assert (await registry.begin_maintenance(first)).status == "granted"


@pytest.mark.asyncio
async def test_exact_uninstall_completion_retry_preserves_owner_ack():
    """A lost finish response must not permanently strand retained credentials."""
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(
        update={"action": "uninstall"}
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(
        initial.model_copy(
            update={
                "revision": 2,
                "connectors": [],
                "installations": [],
                "executionObservations": [],
            }
        )
    )
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    acknowledged = await registry.finish_maintenance(completion)
    assert await registry.finish_maintenance(completion) == acknowledged
    assert not registry._maintenance
    assert not registry._removed_publications


@pytest.mark.asyncio
async def test_lost_begin_reply_retries_only_the_exact_current_owner_request():
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(update={"action": "uninstall"})
    granted = await registry.begin_maintenance(request)
    assert granted.status == "granted"
    await registry.replace(initial.model_copy(update={"revision": 2}))
    assert await registry.begin_maintenance(request) == granted
    with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
        await registry.begin_maintenance(request.model_copy(update={"action": "purge"}))
    assert len(registry._maintenance) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed", ["observed", "operation", "revision", "resource", "host"]
)
async def test_completed_maintenance_receipt_rejects_different_authority(changed):
    registry, initial = await ready_registry()
    request = maintenance(registry, initial.connectors[0]).model_copy(
        update={"action": "uninstall"}
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    empty = initial.model_copy(
        update={
            "revision": 2,
            "connectors": [],
            "installations": [],
            "executionObservations": [],
        }
    )
    await registry.replace(empty)
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    await registry.finish_maintenance(completion)
    if changed == "host":
        await registry.replace(
            empty.model_copy(update={"hostGeneration": str(uuid4()), "revision": 1})
        )
    else:
        value = {
            "observed": {"observed": "compensated"},
            "operation": {"operationId": str(uuid4())},
            "revision": {"expectedRevision": 2},
            "resource": {
                "resource": request.resource.model_copy(update={"resourceRevision": 2})
            },
        }[changed]
        completion = completion.model_copy(update=value)
    with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
        await registry.finish_maintenance(completion)


@pytest.mark.asyncio
async def test_completion_replay_neither_releases_new_grant_nor_reopens_old_grant():
    registry, initial = await ready_registry()
    descriptor = initial.connectors[0]
    old = maintenance(registry, descriptor)
    assert (await registry.begin_maintenance(old)).status == "granted"
    completion = MaintenanceCompletionV1(**old.model_dump(), observed="completed")
    acknowledged = await registry.finish_maintenance(completion)
    with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
        await registry.begin_maintenance(old)
    current = maintenance(registry, descriptor)
    assert (await registry.begin_maintenance(current)).status == "granted"
    assert await registry.finish_maintenance(completion) == acknowledged
    async with registry.admit_verification(
        descriptor, operation_id=current.operationId
    ):
        pass
    with pytest.raises(PluginRuntimeError):
        async with registry.admit_verification(
            descriptor, operation_id=old.operationId
        ):
            pytest.fail("completion ACK must never restore execution authority")


@pytest.mark.asyncio
async def test_old_completion_receipts_are_bounded_and_expired_owner_still_denies():
    now = [0.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    completions = []
    for _ in range(129):
        request = maintenance(registry, initial.connectors[0])
        assert (await registry.begin_maintenance(request)).status == "granted"
        completion = MaintenanceCompletionV1(
            **request.model_dump(), observed="completed"
        )
        await registry.finish_maintenance(completion)
        completions.append(completion)
    with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
        await registry.finish_maintenance(completions[0])
    assert (await registry.finish_maintenance(completions[-1])).status == "granted"
    now[0] = 31.0
    with pytest.raises(PluginRuntimeError):
        await registry.finish_maintenance(completions[-1])


@pytest.mark.asyncio
async def test_key_replace_delete_and_verify_use_same_resource_protection():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    request = maintenance(registry, value)
    assert (await registry.begin_maintenance(request)).status == "granted"
    with pytest.raises(PluginRuntimeError, match="resourceInMaintenance"):
        async with registry.admit(value):
            pytest.fail("ordinary call during maintenance")
    async with registry.admit_verification(value, operation_id=request.operationId):
        assert (
            await registry.begin_maintenance(maintenance(registry, value))
        ).status == "busy"
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(
                MaintenanceCompletionV1(**request.model_dump(), observed="completed")
            )
    await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    )
    with pytest.raises(PluginRuntimeError):
        async with registry.admit_verification(value, operation_id=request.operationId):
            pytest.fail("finished operation borrowed")


@pytest.mark.asyncio
async def test_disable_does_not_revoke_retained_descriptor():
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    initial = HostSnapshotV2.model_validate(snapshot())
    await registry.replace(initial)
    value = initial.connectors[0]
    await registry.attached(initial.hostGeneration, initial.revision, value, object())
    scope = SimpleNamespace(
        reference="ps_retained",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    disabled = initial.model_copy(update={"revision": 2, "connectors": []})
    await registry.replace(disabled)
    assert await registry.eligible() == ()
    async with registry.admit_scope(value, scope_ref=scope.reference):
        pass
    await registry.release_scope(scope.reference)
    with pytest.raises(PluginRuntimeError):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("released scope was admitted")


@pytest.mark.asyncio
async def test_hard_drain_blocks_retained_scopes_without_releasing_or_canceling_calls():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scopes = [
        SimpleNamespace(
            reference=f"ps_drain_{i}",
            thread_id=uuid4(),
            _plugins=(SimpleNamespace(descriptor=value),),
        )
        for i in range(2)
    ]
    for scope in scopes:
        await registry.acquire_scope(scope)
    key = registry.resource_key(registry.resource(value))
    entry = registry._known[key]
    catalog = entry.catalog
    async with registry.admit_scope(value, scope_ref=scopes[0].reference):
        await registry.replace(
            initial.model_copy(update={"revision": 2, "connectors": []})
        )
        # Ordinary disable keeps the already-running logical scope usable.
        async with registry.admit_scope(value, scope_ref=scopes[1].reference):
            pass
        assert (
            await registry.drain(
                value.connectorInstanceId, value.generation, expected_revision=2
            )
            == 1
        )
        await registry.renew(initial.hostGeneration, 2)
        assert entry.draining
        assert entry.in_flight == 1
        assert entry.catalog is catalog
        assert registry._known[key] is entry
        assert not entry.revoked
        for scope in scopes:
            assert registry._scopes[scope.reference][1] == (entry,)
            with pytest.raises(PluginRuntimeError, match="connectorUnavailable"):
                async with registry.admit_scope(value, scope_ref=scope.reference):
                    pytest.fail("hard-drained retained scope admitted a new call")
        # Repeated drain is idempotent, not a second dispatch or reference release.
        assert (
            await registry.drain(
                value.connectorInstanceId, value.generation, expected_revision=2
            )
            == 1
        )
    assert entry.in_flight == 0
    assert all(scope.reference in registry._scopes for scope in scopes)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "generation,revision,error",
    [
        (2, 2, "generationChanged"),
        (1, 1, "staleRevision"),
    ],
)
async def test_failed_hard_drain_leaves_retained_scope_available(
    generation, revision, error
):
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_drain_rejected",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": []}))
    with pytest.raises(PluginRuntimeError, match=error):
        await registry.drain(
            value.connectorInstanceId, generation, expected_revision=revision
        )
    async with registry.admit_scope(value, scope_ref=scope.reference):
        pass


@pytest.mark.asyncio
async def test_hard_drain_cannot_target_known_entries_from_a_retired_host():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    # A removed connection without a scope remains in resource accounting.
    await registry.replace(initial.model_copy(update={"revision": 2, "connectors": []}))
    entry = registry._known[registry.resource_key(registry.resource(value))]
    await registry.replace(
        initial.model_copy(
            update={
                "hostGeneration": str(uuid4()),
                "connectors": [],
            }
        )
    )
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        await registry.drain(
            value.connectorInstanceId, value.generation, expected_revision=1
        )
    assert not entry.draining


@pytest.mark.asyncio
async def test_hard_drain_preserves_other_plugin_and_same_host_known_accounting():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    other_publication = publication()
    other_publication["identity"]["packageId"] = "rhino"
    other_publication["configuration"]["packageId"] = "rhino"
    other_publication["configuration"]["secretSlots"][0]["componentId"] = "rhino"
    published = InstalledPluginPublicationV1.model_validate(other_publication)
    await registry.publish(published)
    other = value.model_copy(
        update={"identity": published.identity, "connectorInstanceId": "ci_" + "a" * 32}
    )
    other_resource = registry.resource(other)
    updated = initial.model_copy(
        update={
            "revision": 2,
            "connectors": [value, other],
            "installations": [
                *initial.installations,
                initial.installations[0].model_copy(
                    update={"resource": other_resource}
                ),
            ],
            "executionObservations": [
                *initial.executionObservations,
                initial.executionObservations[0].model_copy(
                    update={"resource": other_resource}
                ),
            ],
        }
    )
    await registry.replace(updated)
    await registry.attached(updated.hostGeneration, 2, other, object())
    # The first connector has no scope; its known entry still belongs to this Host.
    await registry.replace(
        updated.model_copy(update={"revision": 3, "connectors": [other]})
    )
    entry = registry._known[registry.resource_key(registry.resource(value))]
    assert (
        await registry.drain(
            value.connectorInstanceId, value.generation, expected_revision=3
        )
        == 0
    )
    await registry.renew(updated.hostGeneration, 3)
    assert entry.draining
    async with registry.admit(other):
        pass
    assert not registry._attachments[other.connectorInstanceId].draining


@pytest.mark.asyncio
async def test_two_threads_release_independently():
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    initial = HostSnapshotV2.model_validate(snapshot())
    await registry.replace(initial)
    value = initial.connectors[0]
    await registry.attached(initial.hostGeneration, initial.revision, value, object())
    scopes = [
        SimpleNamespace(
            reference="ps_" + str(i),
            thread_id=uuid4(),
            _plugins=(SimpleNamespace(descriptor=value),),
        )
        for i in range(2)
    ]
    for scope in scopes:
        await registry.acquire_scope(scope)
    await registry.release_scope(scopes[0].reference)
    async with registry.admit_scope(value, scope_ref=scopes[1].reference):
        pass


@pytest.mark.asyncio
async def test_capture_and_maintenance_never_both_win():
    import asyncio

    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_race",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    barrier = asyncio.Event()

    async def pin():
        await barrier.wait()
        try:
            await registry.acquire_scope(scope)
            return True
        except PluginRuntimeError:
            return False

    async def maintain():
        await barrier.wait()
        return (
            await registry.begin_maintenance(maintenance(registry, value))
        ).status == "granted"

    tasks = [asyncio.create_task(pin()), asyncio.create_task(maintain())]
    barrier.set()
    captured, granted = await asyncio.gather(*tasks)
    assert captured != granted


@pytest.mark.asyncio
async def test_stale_and_repeated_observation_cannot_refresh_idle():
    now = [100.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    now[0] += 4
    await registry.replace(initial.model_copy(update={"revision": 2}))
    now[0] += 1
    assert (
        await registry.begin_maintenance(maintenance(registry, initial.connectors[0]))
    ).status == "unverifiable"


@pytest.mark.asyncio
async def test_authoritative_empty_capture_uses_production_adapter(monkeypatch):
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition

    composition = PluginRuntimeComposition()
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    monkeypatch.setattr(
        run_scope,
        "get_skill_runtime_registry",
        lambda: SimpleNamespace(
            make_run_snapshot=lambda sources=(): SimpleNamespace(close=lambda: None),
            plugin_sources=lambda previews: (),
        ),
    )
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await run_scope.capture_logical_scope(uuid4(), uuid4())
    payload = snapshot()
    payload.update(connectors=[], installations=[], executionObservations=[])
    await composition.registry.replace(HostSnapshotV2.model_validate(payload))
    scope = await run_scope.capture_logical_scope(uuid4(), uuid4())
    assert scope._plugins == ()
    assert scope.reference in composition.registry._scopes
    await run_scope.release_logical_scope(scope.reference, scope.thread_id)
    assert scope.reference not in composition.registry._scopes


@pytest.mark.asyncio
async def test_r2_pending_capture_freezes_desired_configuration_without_r1_callable(monkeypatch, tmp_path):
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition

    composition = PluginRuntimeComposition()
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    newer = publication()
    newer["configurationRevision"] = 2
    newer["configuration"]["revision"] = 2
    newer["configuration"]["pendingApply"] = True
    await composition.registry.publish(
        InstalledPluginPublicationV1.model_validate(newer)
    )
    payload = snapshot()
    payload.update(
        connectors=[],
        executionObservations=[],
        installations=[
            {
                "resource": composition.registry.resource(
                    InstalledPluginPublicationV1.model_validate(newer)
                ).model_dump(),
                "enabled": True,
                "generation": 0,
            }
        ],
    )
    await composition.registry.replace(HostSnapshotV2.model_validate(payload))
    from contextlib import asynccontextmanager

    from app.agent.params.skills.registry import SkillRuntimeRegistry
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import ToolPreferenceV2

    @asynccontextmanager
    async def preferences():
        async def read(identity, preview):
            return StablePreferenceSnapshot(identity=identity, revision=1, tools=[
                ToolPreferenceV2(nativeToolName=tool.name, semanticFingerprint=tool.semanticFingerprint, permission="ask")
                for tool in preview.publication.tools])
        yield SimpleNamespace(read=read)

    monkeypatch.setattr(run_scope, "public_preferences", preferences)
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: SkillRuntimeRegistry(tmp_path))
    scope = await run_scope.capture_logical_scope(uuid4(), uuid4())
    try:
        assert scope._plugins == () and len(scope.configurations) == 1
        assert scope.configurations[0].configuration_revision == 2
        assert not composition.registry._known
        async with run_scope.borrow_logical_catalog(scope) as catalog:
            assert not catalog.tools_by_adapter_name
    finally:
        await run_scope.release_logical_scope(scope.reference, scope.thread_id)


@pytest.mark.asyncio
async def test_resume_and_other_thread_run_insertion_block_terminal_commit():
    registry, initial = await ready_registry()
    thread = uuid4()
    scope = SimpleNamespace(
        reference="ps_original",
        thread_id=thread,
        _plugins=(SimpleNamespace(descriptor=initial.connectors[0]),),
    )
    await registry.acquire_scope(scope)
    epoch, _ = await registry.settlement_boundary(scope.reference)
    await registry.register_admission(scope.reference)
    assert not await registry.settle_scope(scope.reference, epoch, set())
    epoch, pending = await registry.settlement_boundary(scope.reference)
    other = SimpleNamespace(reference="ps_next", thread_id=thread, _plugins=())
    await registry.acquire_scope(other)
    assert not await registry.settle_scope(scope.reference, epoch, pending)


async def terminal_fixture(
    monkeypatch,
    *,
    status="success",
    tasks=None,
    queued=False,
    attempt="completed",
    missing=False,
    read_error=False,
    race=False,
    history=0,
    checkpoint_missing=False,
    with_plugin=False,
    late_attempt=False,
):
    from contextlib import asynccontextmanager

    import langgraph_sdk
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from pydantic import SecretStr

    composition = PluginRuntimeComposition()
    registry = composition.registry
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    monkeypatch.setattr(
        run_scope,
        "get_skill_runtime_registry",
        lambda: SimpleNamespace(
            make_run_snapshot=lambda sources=(): SimpleNamespace(close=lambda: None),
            plugin_sources=lambda previews: (),
        ),
    )
    payload = snapshot()
    if with_plugin:
        await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    else:
        payload.update(connectors=[], installations=[], executionObservations=[])
    await registry.replace(HostSnapshotV2.model_validate(payload))
    if with_plugin:
        installed = HostSnapshotV2.model_validate(payload)
        await registry.attached(installed.hostGeneration, installed.revision, installed.connectors[0], object())
        from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
        from app.agent.plugin_runtime.types import ToolPreferenceV2

        @asynccontextmanager
        async def preferences():
            async def read(identity, preview):
                return StablePreferenceSnapshot(identity=identity, revision=1, tools=[
                    ToolPreferenceV2(nativeToolName=tool.name, semanticFingerprint=tool.semanticFingerprint, permission="ask")
                    for tool in preview.publication.tools])
            yield SimpleNamespace(read=read)

        monkeypatch.setattr(run_scope, "public_preferences", preferences)
    scope = await run_scope.capture_logical_scope(uuid4(), uuid4())
    token = await registry.register_admission(scope.reference)
    run_id = str(uuid4())
    record = {
        "run_id": run_id,
        "thread_id": str(scope.thread_id),
        "status": status,
        "metadata": {
            run_scope.PLUGIN_SCOPE_KEY: scope.reference,
            run_scope.PLUGIN_ADMISSION_KEY: token,
        },
    }
    calls = []
    old_records = [
        {**record, "run_id": str(uuid4()), "status": "success", "metadata": {}}
        for _ in range(history)
    ]

    async def list_runs(thread, **kwargs):
        calls.append("list")
        active_status = kwargs.pop("status", None)
        assert kwargs["limit"] == 100 and kwargs["offset"] >= 0
        records = ([] if missing else [record]) + old_records
        if queued:
            records.append(
                {**record, "run_id": str(uuid4()), "status": "pending", "metadata": {}}
            )
        if active_status is not None:
            records = [value for value in records if value["status"] == active_status]
        return records[kwargs["offset"] : kwargs["offset"] + kwargs["limit"]]

    async def get_run(thread, actual_run_id):
        calls.append("get")
        if read_error:
            raise TimeoutError("PRIVATE-SDK-ERROR")
        assert actual_run_id == run_id
        return record

    async def get_state(thread):
        calls.append("state")
        if race:
            await registry.register_admission(scope.reference)
        return {
            "checkpoint": {} if checkpoint_missing else {"checkpoint_id": str(uuid4())},
            "next": [],
            "tasks": tasks or [],
            "interrupts": [],
        }

    async def search_items(namespace, **kwargs):
        calls.append("attempts")
        from datetime import UTC, datetime

        from app.agent.params.middleware.approval.gate import ExecutionAttempt
        from langgraph.store.memory import InMemoryStore

        assert kwargs["filter"] == {
            "identity": {"logicalRunId": str(scope.logical_run_id)},
            "state": {"$ne": "completed"},
        }

        value = ExecutionAttempt(
            attemptKey="a" * 64,
            identity={
                "schemaVersion": 2,
                "logicalRunId": str(scope.logical_run_id),
                "threadId": str(scope.thread_id),
                "toolCallId": "fixture-call",
                "workspaceId": str(uuid4()),
                "workspaceBindingVersion": 1,
                "permissionProfileRevision": 1,
                "normalizedActionHash": "a" * 64,
            },
            permitId=uuid4(),
            state=(
                "unknown" if late_attempt and calls.count("attempts") > 1 else attempt
            ),
            claimedAt=datetime.now(UTC),
        ).storage_value()
        memory = InMemoryStore()
        for index in range(history):
            memory.put(
                namespace,
                f"old-{index}",
                {
                    **value,
                    "identity": {**value["identity"], "logicalRunId": str(uuid4())},
                },
                index=False,
            )
        memory.put(namespace, "current", value, index=False)
        return {
            "items": [
                {"value": item.value}
                for item in memory.search(
                    namespace,
                    filter=kwargs["filter"],
                    limit=kwargs["limit"],
                    offset=kwargs["offset"],
                )
            ]
        }

    client = SimpleNamespace(
        runs=SimpleNamespace(list=list_runs, get=get_run),
        threads=SimpleNamespace(get_state=get_state),
        store=SimpleNamespace(search_items=search_items),
    )

    @asynccontextmanager
    async def open_client(**kwargs):
        yield client

    monkeypatch.setattr(langgraph_sdk, "get_client", open_client)
    monkeypatch.setattr(
        run_scope,
        "load_permission_profile_control_environment",
        lambda _: SimpleNamespace(
            agent_server_url="http://127.0.0.1:8199",
            agent_server_runtime_token=SecretStr("sdk-test-only"),
        ),
    )
    return composition, scope, calls


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["success", "error", "timeout", "interrupted"])
async def test_official_terminal_readback_releases_only_this_scope(monkeypatch, status):
    from app.agent.plugin_runtime import run_scope

    composition, scope, calls = await terminal_fixture(monkeypatch, status=status)
    other = SimpleNamespace(reference="ps_other", thread_id=uuid4(), _plugins=())
    await composition.registry.acquire_scope(other)
    assert await run_scope.settle_logical_scope(scope.reference) == "released"
    assert calls == ["list", "list", "attempts", "list", "get", "state", "attempts"]
    assert other.reference in composition.registry._scopes


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "options,expected",
    [
        ({"tasks": [{"interrupts": [{"id": "approval"}]}]}, "retained"),
        ({"queued": True}, "retained"),
        ({"attempt": "unknown"}, "retained"),
        ({"missing": True}, "unverifiable"),
        ({"read_error": True}, "unverifiable"),
        ({"race": True}, "unverifiable"),
        ({"checkpoint_missing": True}, "unverifiable"),
    ],
)
async def test_pending_unknown_and_concurrent_resume_retain_scope(
    monkeypatch, options, expected
):
    from app.agent.plugin_runtime import run_scope

    composition, scope, _ = await terminal_fixture(monkeypatch, **options)
    assert await run_scope.settle_logical_scope(scope.reference) == expected
    assert scope.reference in composition.logical_scopes
    assert scope.reference in composition.registry._scopes


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "attempt,expected", [("completed", "released"), ("unknown", "retained")]
)
async def test_recent_scope_and_filtered_attempts_settle_with_over_1000_old_records(
    monkeypatch, attempt, expected
):
    from app.agent.plugin_runtime import run_scope

    _, scope, calls = await terminal_fixture(monkeypatch, history=1001, attempt=attempt)
    assert await run_scope.settle_logical_scope(scope.reference) == expected
    assert calls == (
        ["list", "list", "attempts"]
        if attempt == "unknown"
        else ["list", "list", "attempts", "list", "get", "state", "attempts"]
    )


@pytest.mark.asyncio
async def test_known_unknown_retains_resource_without_reading_history(monkeypatch):
    from app.agent.plugin_runtime import run_scope

    composition, scope, calls = await terminal_fixture(
        monkeypatch, attempt="unknown", with_plugin=True
    )
    assert await run_scope.settle_logical_scope(scope.reference) == "retained"
    assert scope.reference in composition.logical_scopes
    assert scope.reference in composition.registry._scopes
    assert calls == ["list", "list", "attempts"]


@pytest.mark.asyncio
async def test_attempt_created_during_terminal_readback_still_retains_resource(monkeypatch):
    from app.agent.plugin_runtime import run_scope

    composition, scope, calls = await terminal_fixture(
        monkeypatch, late_attempt=True, with_plugin=True
    )
    assert await run_scope.settle_logical_scope(scope.reference) == "retained"
    assert scope.reference in composition.logical_scopes
    assert scope.reference in composition.registry._scopes
    assert calls == ["list", "list", "attempts", "list", "get", "state", "attempts"]


@pytest.mark.asyncio
async def test_missing_admission_beyond_bounded_history_never_releases(monkeypatch):
    from app.agent.plugin_runtime import run_scope

    composition, scope, _ = await terminal_fixture(
        monkeypatch, history=1001, missing=True
    )
    assert await run_scope.settle_logical_scope(scope.reference) == "unverifiable"
    assert scope.reference in composition.registry._scopes


@pytest.mark.asyncio
async def test_verification_timeout_cannot_finish_from_pre_dispatch_idle():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    request = maintenance(registry, value)
    assert (await registry.begin_maintenance(request)).status == "granted"
    with pytest.raises(TimeoutError):
        async with registry.admit_verification(value, operation_id=request.operationId):
            raise TimeoutError("read still running")
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="completed")
        )
    assert (
        await registry.begin_maintenance(maintenance(registry, value))
    ).status == "busy"
    newer = snapshot()
    newer.update(hostGeneration=initial.hostGeneration, revision=2)
    newer["executionObservations"][0]["sequence"] = 2
    await registry.replace(HostSnapshotV2.model_validate(newer))
    await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
    )


@pytest.mark.asyncio
async def test_host_change_revokes_disabled_retained_transport_without_dropping_reference():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_old_host",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    await registry.replace(
        initial.model_copy(
            update={"revision": 2, "connectors": [], "executionObservations": []}
        )
    )
    await registry.replace(
        initial.model_copy(
            update={
                "hostGeneration": str(uuid4()),
                "revision": 1,
                "connectors": [],
                "executionObservations": [],
            }
        )
    )
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("old Host authentication admitted")
    assert scope.reference in registry._scopes
    assert (
        await registry.begin_maintenance(maintenance(registry, value))
    ).status == "busy"


@pytest.mark.asyncio
async def test_same_resource_reconnect_retains_scope_and_refreshes_only_transport():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_reconnect",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    payload = snapshot()
    payload.update(hostGeneration=initial.hostGeneration, revision=2)
    payload["connectors"][0].update(generation=2, bearerToken="r" * 64)
    payload["installations"][0]["generation"] = 2
    payload["executionObservations"][0].update(generation=2, sequence=1)
    newer = HostSnapshotV2.model_validate(payload)
    await registry.replace(newer)
    await registry.attached(newer.hostGeneration, 2, newer.connectors[0], object())
    actual = await registry.resource_connection(registry.resource(value))
    assert actual.generation == 2
    async with registry.admit_scope(actual, scope_ref=scope.reference):
        pass
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("old generation token reused")


@pytest.mark.asyncio
async def test_inventory_omission_requires_exact_uninstall_maintenance():
    registry, initial = await ready_registry()
    empty = initial.model_copy(
        update={
            "revision": 2,
            "connectors": [],
            "installations": [],
            "executionObservations": [],
        }
    )
    with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
        await registry.replace(empty)
    value = initial.connectors[0]
    request = maintenance(registry, value).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(empty)
    with pytest.raises(PluginRuntimeError, match="missingValidatedPublication"):
        await registry.preview(value.identity.packageId)
    decision = await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    )
    assert (
        decision.operationId == request.operationId
        and decision.revision == request.expectedRevision
    )
    assert await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    ) == decision
    assert registry.resource_key(request.resource) not in registry._maintenance
    with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "generation,state,expected",
    [(0, None, "granted"), (1, None, "unverifiable"), (1, "unknown", "unverifiable")],
)
async def test_first_key_requires_authoritative_never_started_inventory(
    generation, state, expected
):
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    payload["installations"][0]["generation"] = generation
    if state:
        payload["executionObservations"] = [
            {
                "resource": payload["installations"][0]["resource"],
                "generation": generation,
                "sequence": 0,
                "state": state,
                "ageMilliseconds": 0,
            }
        ]
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=initial.installations[0].resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == expected


@pytest.mark.asyncio
async def test_tool_reply_and_zero_inflight_do_not_prove_background_terminal():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_background",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    epoch, pending = await registry.settlement_boundary(scope.reference)
    async with registry.admit_scope(value, scope_ref=scope.reference):
        pass
    assert not await registry.settle_scope(scope.reference, epoch, pending)
    payload = snapshot()
    payload.update(hostGeneration=initial.hostGeneration, revision=2)
    payload["executionObservations"][0]["sequence"] = 2
    await registry.replace(HostSnapshotV2.model_validate(payload))
    assert await registry.settle_scope(scope.reference, epoch, pending)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed",
    ["secret", "positiveGeneration", "hostGeneration", "unknown", "running", "history"],
)
async def test_first_key_completion_preserves_original_grant_after_publication(changed):
    registry = PluginRegistry()
    old = publication()
    old.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    old["configuration"].update(revision=0, effectiveResourceRevision=0)
    await registry.publish(InstalledPluginPublicationV1.model_validate(old))
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    payload["installations"] = [
        {
            "resource": registry.resource(
                InstalledPluginPublicationV1.model_validate(old)
            ).model_dump(),
            "enabled": True,
            "generation": 0,
        }
    ]
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=initial.installations[0].resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    updated = {**old, "secretRevision": 1}
    if changed == "history":
        await registry.publish(
            InstalledPluginPublicationV1.model_validate(publication())
        )
        running_payload = snapshot()
        running_payload["revision"] = 2
        running_snapshot = HostSnapshotV2.model_validate(running_payload)
        await registry.replace(running_snapshot)
        await registry.attached(
            running_snapshot.hostGeneration, 2, running_snapshot.connectors[0], object()
        )
    await registry.publish(InstalledPluginPublicationV1.model_validate(updated))
    payload["revision"] = 3 if changed == "history" else 2
    payload["installations"][0]["resource"]["secretRevision"] = 1
    if changed in {"positiveGeneration", "unknown", "running"}:
        payload["installations"][0]["generation"] = 1
    if changed in {"unknown", "running"}:
        payload["executionObservations"] = [
            {
                "resource": payload["installations"][0]["resource"],
                "generation": 1,
                "sequence": 0,
                "state": changed,
                "ageMilliseconds": 0,
            }
        ]
    if changed == "hostGeneration":
        payload["hostGeneration"] = str(uuid4())
    await registry.replace(HostSnapshotV2.model_validate(payload))
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    if changed != "secret":
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(completion)
        assert registry.resource_key(request.resource) in registry._maintenance
    else:
        decision = await registry.finish_maintenance(completion)
        assert decision.resource == request.resource
        assert decision.operationId == request.operationId
        assert decision.revision == 1
        assert await registry.finish_maintenance(completion) == decision
        assert registry.resource_key(request.resource) not in registry._maintenance
        with pytest.raises(PluginRuntimeError, match="maintenanceOperationMismatch"):
            await registry.finish_maintenance(
                completion.model_copy(update={"observed": "compensated"})
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "initial_generation,changed",
    [
        (0, None),
        (1, None),
        (0, "secret"),
        (0, "host"),
        (0, "generation"),
        (0, "revision"),
        (0, "rollback"),
        (0, "oldBarrier"),
        (0, "currentBarrier"),
    ],
)
async def test_first_prepare_finishes_only_original_never_started_grant(
    initial_generation, changed
):
    registry = PluginRegistry()
    old = publication()
    old.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    old["configuration"].update(revision=0, effectiveResourceRevision=0)
    old_publication = InstalledPluginPublicationV1.model_validate(old)
    await registry.publish(old_publication)
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    old_resource = registry.resource(old_publication)
    payload["installations"] = [
        {
            "resource": old_resource.model_dump(),
            "enabled": True,
            "generation": initial_generation,
        }
    ]
    if initial_generation:
        payload["executionObservations"] = [
            {
                "resource": old_resource.model_dump(),
                "generation": 1,
                "sequence": 1,
                "state": "idle",
                "ageMilliseconds": 0,
            }
        ]
    await registry.replace(HostSnapshotV2.model_validate(payload))
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=old_resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    prepared = publication()
    prepared["secretRevision"] = 1 if changed == "secret" else 0
    if changed == "revision":
        prepared.update(configurationRevision=2, resourceRevision=2)
        prepared["configuration"].update(revision=2, effectiveResourceRevision=2)
    await registry.publish(InstalledPluginPublicationV1.model_validate(prepared))
    payload = snapshot()
    payload["revision"] = 2
    payload["connectors"][0]["secretRevision"] = prepared["secretRevision"]
    payload["installations"][0]["resource"]["secretRevision"] = prepared[
        "secretRevision"
    ]
    payload["executionObservations"][0].update(state="unknown", sequence=0)
    payload["executionObservations"][0]["resource"]["secretRevision"] = prepared[
        "secretRevision"
    ]
    if changed == "host":
        payload["hostGeneration"] = str(uuid4())
    if changed == "generation":
        payload["connectors"][0]["generation"] = 2
        payload["installations"][0]["generation"] = 2
        payload["executionObservations"][0]["generation"] = 2
    if changed == "revision":
        payload["connectors"][0].update(configurationRevision=2, resourceRevision=2)
        payload["installations"][0]["resource"].update(
            configurationRevision=2, resourceRevision=2
        )
        payload["executionObservations"][0]["resource"].update(
            configurationRevision=2, resourceRevision=2
        )
    current = HostSnapshotV2.model_validate(payload)
    await registry.replace(current)
    await registry.attached(current.hostGeneration, 2, current.connectors[0], object())
    if changed == "rollback":
        payload["revision"] = 3
        payload["connectors"][0]["generation"] = 2
        payload["installations"][0]["generation"] = 2
        payload["executionObservations"][0]["generation"] = 2
        newer = HostSnapshotV2.model_validate(payload)
        await registry.replace(newer)
        await registry.attached(newer.hostGeneration, 3, newer.connectors[0], object())
        payload.update(revision=4, connectors=[])
        payload["installations"][0]["generation"] = 1
        await registry.replace(HostSnapshotV2.model_validate(payload))
    if changed in {"oldBarrier", "currentBarrier"}:
        resource = (
            old_resource
            if changed == "oldBarrier"
            else registry.resource(current.connectors[0])
        )
        registry._required_observations[registry.resource_key(resource)] = {1: 0}
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    candidate = SimpleNamespace(
        reference="ps_prepare_race",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=current.connectors[0]),),
    )
    with pytest.raises(PluginRuntimeError):
        await registry.acquire_scope(candidate)
    assert candidate.reference not in registry._scopes
    if initial_generation or changed:
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(completion)
    else:
        assert (await registry.finish_maintenance(completion)).resource == old_resource
        for action in ("configure", "verify", "update", "uninstall"):
            next_request = MaintenanceRequestV1(
                operationId=str(uuid4()),
                resource=registry.resource(current.connectors[0]),
                expectedRevision=registry.revision,
                action=action,
            )
            assert (
                await registry.begin_maintenance(next_request)
            ).status == "unverifiable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "original_cfg,target_cfg,prepared,changed_values,allowed,observed",
    [
        (1, 1, True, False, True, "completed"),
        (5, 5, True, False, True, "completed"),
        (0, 1, True, False, True, "completed"),
        (0, 2, True, False, False, "completed"),
        (5, 6, True, False, False, "completed"),
        (5, 5, False, False, True, "completed"),
        (5, 5, False, True, False, "completed"),
        (5, 6, False, True, False, "completed"),
        (5, 6, False, True, True, "compensated"),
    ],
)
async def test_never_started_completion_follows_actual_original_configuration_cas(
    original_cfg,
    target_cfg,
    prepared,
    changed_values,
    allowed,
    observed,
):
    from copy import deepcopy

    registry = PluginRegistry()
    original = publication()
    original.update(
        configurationRevision=original_cfg, resourceRevision=0, secretRevision=0
    )
    original["configuration"].update(
        revision=original_cfg,
        effectiveResourceRevision=0,
        ordinarySchema={
            "type": "object",
            "properties": {"units": {"type": "string"}},
            "additionalProperties": False,
            "required": ["units"],
        },
        values={"units": "m"} if original_cfg else {},
    )
    original_pub = InstalledPluginPublicationV1.model_validate(original)
    await registry.publish(original_pub)
    original_resource = registry.resource(original_pub)
    payload = snapshot()
    payload.update(
        connectors=[],
        executionObservations=[],
        installations=[
            {
                "resource": original_resource.model_dump(),
                "enabled": True,
                "generation": 0,
            }
        ],
    )
    await registry.replace(HostSnapshotV2.model_validate(payload))
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=original_resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    target = deepcopy(original)
    target.update(
        configurationRevision=target_cfg,
        resourceRevision=target_cfg if prepared else 0,
        secretRevision=0 if prepared else 1,
    )
    target["configuration"].update(
        revision=target_cfg,
        effectiveResourceRevision=target_cfg if prepared else 0,
        values={"units": "mm" if changed_values else "m"},
    )
    target_pub = InstalledPluginPublicationV1.model_validate(target)
    await registry.publish(target_pub)
    target_resource = registry.resource(target_pub)
    payload.update(
        revision=2,
        installations=[
            {
                "resource": target_resource.model_dump(),
                "enabled": True,
                "generation": 1 if prepared else 0,
            }
        ],
    )
    if prepared:
        descriptor = {**snapshot()["connectors"][0], **target_resource.model_dump()}
        payload["connectors"] = [descriptor]
        payload["executionObservations"] = [
            {
                "resource": target_resource.model_dump(),
                "generation": 1,
                "sequence": 0,
                "state": "unknown",
                "ageMilliseconds": 0,
            }
        ]
    current = HostSnapshotV2.model_validate(payload)
    await registry.replace(current)
    if prepared:
        await registry.attached(
            current.hostGeneration, 2, current.connectors[0], object()
        )
    completion = MaintenanceCompletionV1(**request.model_dump(), observed=observed)
    if allowed:
        assert (
            await registry.finish_maintenance(completion)
        ).resource == original_resource
    else:
        with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
            await registry.finish_maintenance(completion)
