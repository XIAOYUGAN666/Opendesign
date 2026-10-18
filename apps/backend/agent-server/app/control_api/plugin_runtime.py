from __future__ import annotations

import asyncio
import json
import math
import re
from uuid import UUID

from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.plugin_runtime.diagnostics import diagnose, diagnose_application_info
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.run_scope import (
    public_preferences,
    settle_existing_scopes,
)
from app.agent.plugin_runtime.types import (
    SOURCE_IDENTITY,
    ConnectorDescriptorV2,
    DiagnosticResponseV1,
    DiagnosticResponseV2,
    DrainResponseV1,
    EndTaskRequestV1,
    EndTaskResultV1,
    EndTaskStateV1,
    ExpectedConnectorV1,
    HostRevisionV1,
    HostSnapshotV2,
    InstalledPluginSubmissionV1,
    MaintenanceCompletionV1,
    MaintenanceDecisionV1,
    MaintenanceRequestV1,
    PluginIdentityV2,
    PluginToolsV1,
    PluginToolsV2,
    PreferenceResponseV1,
    PreferenceResponseV2,
    RegistryStatusV1,
    RFEMDiagnosticV1,
    RFEMDiagnosticV2,
    ToolPreferencesUpdateV1,
    ToolPreferencesUpdateV2,
)
from app.control_api.auth import has_expected_control_host, has_plugin_role


def response(model, value):
    return JSONResponse(
        model.model_validate(value).model_dump(mode="json", by_alias=True)
    )


def authorize(request: Request, role: str) -> JSONResponse | None:
    if (
        not has_expected_control_host(request)
        or request.url.query
        or len(request.headers.getlist("host")) != 1
        or len(request.headers.getlist("authorization")) != 1
    ):
        return JSONResponse({"error": {"category": "invalidRequest"}}, status_code=400)
    if not has_plugin_role(request, role):
        return JSONResponse({"error": {"category": "forbidden"}}, status_code=403)
    return None


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicateField")
        result[key] = value
    return result


def _reject_nonfinite(_value):
    raise ValueError("invalidJsonConstant")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("invalidJsonNumber")
    return number


async def body(request: Request, model, *, context=None):
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > getattr(model, "body_limit", 65536):
            raise PluginRuntimeError("requestTooLarge")
        payload.extend(chunk)
    try:
        return model.model_validate(
            json.loads(
                bytes(payload).decode("utf-8"),
                object_pairs_hook=_pairs,
                parse_constant=_reject_nonfinite,
                parse_float=_finite_float,
            ), context=context
        )
    except (ValueError, UnicodeDecodeError, ValidationError, RecursionError):
        raise PluginRuntimeError("invalidRequest") from None


def failure(error: PluginRuntimeError) -> JSONResponse:
    status = (
        413
        if error.category == "requestTooLarge"
        else 422
        if error.category == "invalidRequest"
        else 409
    )
    return JSONResponse({"error": {"category": error.category}}, status_code=status)


async def end_task(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from app.agent.approval_state import ApprovalStateError
    from app.security.approval_resume import (
        ApprovalResumeError,
        _status_for,
        get_approval_resume_coordinator,
    )
    from app.security.auth import (
        _bound_thread_metadata,
        _require_execution_version,
        _revalidate_binding,
    )

    try:
        value = await body(request, EndTaskRequestV1)
        if value.threadId != request.path_params["thread_id"]:
            raise PluginRuntimeError("invalidRequest")
        thread_id = UUID(value.threadId)
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        result = await get_approval_resume_coordinator().end_task(value)
        return response(EndTaskResultV1, result)
    except PluginRuntimeError as error:
        return failure(error)
    except (ApprovalResumeError, ApprovalStateError) as error:
        return JSONResponse(
            {"error": {"category": error.category}},
            status_code=_status_for(error.category),
        )


async def end_task_state(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from app.agent.approval_state import ApprovalStateError
    from app.security.approval_resume import (
        ApprovalResumeError,
        _status_for,
        get_approval_resume_coordinator,
    )
    from app.security.auth import (
        _bound_thread_metadata,
        _require_execution_version,
        _revalidate_binding,
    )

    try:
        raw_thread = request.path_params["thread_id"]
        try:
            thread_id = UUID(raw_thread)
        except ValueError as error:
            raise PluginRuntimeError("invalidRequest") from error
        if str(thread_id) != raw_thread:
            raise PluginRuntimeError("invalidRequest")
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        state = await get_approval_resume_coordinator().read_end_state(thread_id)
        return response(EndTaskStateV1, state)
    except PluginRuntimeError as error:
        return failure(error)
    except (ApprovalResumeError, ApprovalStateError) as error:
        return JSONResponse(
            {"error": {"category": error.category}},
            status_code=_status_for(error.category),
        )


async def host_snapshot(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        registry = get_plugin_runtime_composition().registry
        snapshot = await body(request, HostSnapshotV2, context=await registry.snapshot_context())
        await registry.replace(snapshot)

        async def attach(descriptor):
            catalog, category = None, None
            try:
                async with asyncio.timeout(10):
                    async with discover_connector(
                        descriptor, cache_mode="refresh", expected_digest=descriptor.toolCatalogDigest
                    ) as result:
                        catalog = result
            except PluginRuntimeError as error:
                category = error.category
            except Exception:
                category = "connectorUnavailable"
            await registry.attached(
                snapshot.hostGeneration,
                snapshot.revision,
                descriptor,
                catalog,
                error=category,
            )

        await asyncio.gather(
            *(attach(descriptor) for descriptor in snapshot.connectors)
        )
        await settle_existing_scopes()
        return response(RegistryStatusV1, await registry.status())
    except PluginRuntimeError as error:
        return failure(error)


async def host_status(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    await settle_existing_scopes()
    return response(
        RegistryStatusV1, await get_plugin_runtime_composition().registry.status()
    )


async def host_snapshot_receipt(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        registry = get_plugin_runtime_composition().registry
        snapshot = await body(request, HostSnapshotV2, context=await registry.snapshot_context())
        await registry.require_snapshot_receipt(snapshot)
        return response(RegistryStatusV1, await registry.status())
    except PluginRuntimeError as error:
        return failure(error)


async def renew(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        value = await body(request, HostRevisionV1)
        registry = get_plugin_runtime_composition().registry
        await registry.renew(value.hostGeneration, value.revision)
        return response(RegistryStatusV1, await registry.status())
    except PluginRuntimeError as error:
        return failure(error)


def connector_id(request: Request) -> str:
    value = request.path_params.get("connector_id", "")
    if not re.fullmatch(r"ci_[0-9a-f]{32}", value):
        raise PluginRuntimeError("invalidRequest")
    return value


async def drain(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        value = await body(request, ExpectedConnectorV1)
        registry = get_plugin_runtime_composition().registry
        # Validate the host revision and mark drain within the same registry lock.
        count = await registry.drain(
            connector_id(request),
            value.expectedGeneration,
            expected_revision=value.expectedRevision,
        )
        return response(
            DrainResponseV1,
            {"schemaVersion": 1, "inFlight": count, "status": "draining"},
        )
    except PluginRuntimeError as error:
        return failure(error)


async def connectors(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    return response(
        RegistryStatusV1, await get_plugin_runtime_composition().registry.status()
    )


async def tools(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    try:
        identity = connector_id(request)
        (
            descriptor,
            discovered,
        ) = await get_plugin_runtime_composition().registry.connection(identity)
        native_names = {item["name"] for item in discovered.descriptors}
        async with public_preferences() as preferences:
            current = await preferences.read(
                identity,
                native_names,
                package_id=descriptor.packageId,
                generation=descriptor.generation,
                tool_catalog_digest=discovered.digest,
            )
        result = {
            "schemaVersion": 1,
            "connectorInstanceId": identity,
            "generation": descriptor.generation,
            "revision": current.revision,
            "toolCatalogDigest": discovered.digest,
            "tools": [
                {
                    **item,
                    "nativeToolName": item["name"],
                    "adapterToolName": identity + "_" + item["name"],
                    "risk": (
                        entry.risk
                        if (entry := discovered.catalog.tools_by_adapter_name.get(
                            identity + "_" + item["name"]
                        )) is not None
                        else "unknown"
                    ),
                    "enabled": current.selection(item["name"]).enabled,
                    "approval": current.selection(item["name"]).approval,
                }
                for item in discovered.descriptors
            ],
        }
        encoded = json.dumps(result, ensure_ascii=False).encode("utf-8")
        if len(encoded) > 4 * 1024 * 1024:
            raise PluginRuntimeError("catalogTooLarge")
        return response(PluginToolsV1, result)
    except PluginRuntimeError as error:
        return failure(error)
    except Exception:
        return failure(PluginRuntimeError("preferencesUnavailable"))


async def update_preferences(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    try:
        value = await body(request, ToolPreferencesUpdateV1)
        identity = connector_id(request)
        registry = get_plugin_runtime_composition().registry
        descriptor, discovered = await registry.connection(
            identity, generation=value.expectedGeneration
        )
        async with public_preferences() as preferences:
            current = await preferences.update(
                identity,
                {item["name"] for item in discovered.descriptors},
                value.expectedRevision,
                value.tools,
                boundary=registry.configuration(descriptor),
                package_id=descriptor.packageId,
                generation=descriptor.generation,
                tool_catalog_digest=discovered.digest,
            )
        return response(
            PreferenceResponseV1,
            {
                "schemaVersion": 1,
                "connectorInstanceId": identity,
                "generation": descriptor.generation,
                **current.model_dump(
                    exclude={"packageId", "generation", "toolCatalogDigest"}
                ),
            },
        )
    except PluginRuntimeError as error:
        return failure(error)
    except Exception:
        return failure(PluginRuntimeError("preferencesUnavailable"))


async def diagnostic(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    try:
        rfem = request.url.path.endswith("/rfem")
        value = await body(request, RFEMDiagnosticV1 if rfem else ExpectedConnectorV1)
        result = await diagnose(
            get_plugin_runtime_composition().registry,
            connector_id(request),
            value.expectedGeneration,
            value.expectedRevision,
            kind=value.kind if rfem else "mcp",
        )
        return response(DiagnosticResponseV1, result)
    except PluginRuntimeError as error:
        return failure(error)
    except Exception:
        return failure(PluginRuntimeError("diagnosticUnavailable"))


async def diagnostic_v2(request: Request) -> JSONResponse:
    """Fixed Host-only future handler; T20 owns registration and operation borrow."""
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        value = await body(request, RFEMDiagnosticV2)
        registry = get_plugin_runtime_composition().registry
        descriptor, _ = await registry.connection(
            connector_id(request), generation=value.expectedGeneration,
            revision=value.expectedRevision,
        )
        if not isinstance(descriptor, ConnectorDescriptorV2):
            raise PluginRuntimeError("diagnosticUnavailable")
        result = await diagnose_application_info(
            registry, descriptor, value, revision=registry.revision,
        )
        return response(DiagnosticResponseV2, result)
    except PluginRuntimeError as error:
        return failure(error)


def package_identity(request: Request) -> PluginIdentityV2:
    try:
        return PluginIdentityV2(
            sourceIdentity=SOURCE_IDENTITY,
            packageId=request.path_params.get("package_id", ""),
        )
    except ValidationError:
        raise PluginRuntimeError("invalidRequest") from None


async def installation(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        identity = package_identity(request)
        submission = await body(request, InstalledPluginSubmissionV1)
        from app.agent.plugin_runtime.publication import derive_publication
        publication = derive_publication(submission)
        if publication.identity != identity:
            raise PluginRuntimeError("invalidRequest")
        registry = get_plugin_runtime_composition().registry
        await registry.publish(publication)
        return response(RegistryStatusV1, await registry.status())
    except PluginRuntimeError as error:
        return failure(error)


async def package_tools(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    try:
        identity = package_identity(request)
        preview, active_threads = await get_plugin_runtime_composition().registry.preview_with_active_threads(
            identity
        )
        async with public_preferences() as preferences:
            current = await preferences.read(identity, preview)
        return response(
            PluginToolsV2,
            {
                "identity": identity,
                "revision": current.revision,
                "toolCatalogDigest": preview.publication.toolCatalogDigest,
                "tools": preview.publication.tools,
                "activeThreadIds": active_threads,
            },
        )
    except PluginRuntimeError as error:
        return failure(error)
    except Exception:  # noqa: BLE001 - Only safe SDK/validation categories reach UI.
        return failure(PluginRuntimeError("preferencesUnavailable"))


async def maintenance(request: Request) -> JSONResponse:
    if (denied := authorize(request, "host")) is not None:
        return denied
    try:
        identity = package_identity(request)
        registry = get_plugin_runtime_composition().registry
        model = MaintenanceRequestV1 if request.method == "POST" else MaintenanceCompletionV1
        value = await body(request, model)
        if value.resource.identity != identity:
            raise PluginRuntimeError("invalidRequest")
        if request.method == "POST":
            await settle_existing_scopes()
            return response(MaintenanceDecisionV1, await registry.begin_maintenance(value))
        return response(MaintenanceDecisionV1, await registry.finish_maintenance(value))
    except PluginRuntimeError as error:
        return failure(error)


async def package_preferences(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    try:
        identity = package_identity(request)
        registry = get_plugin_runtime_composition().registry
        preview = await registry.preview(identity.packageId)
        async with public_preferences() as preferences:
            if request.method == "GET":
                current = await preferences.read(identity, preview)
            else:
                value = await body(request, ToolPreferencesUpdateV2)
                if value.identity != identity:
                    raise PluginRuntimeError("invalidRequest")
                current = await preferences.update(
                    identity,
                    preview,
                    value.expectedRevision,
                    value.tools,
                    boundary=registry.publication_boundary(preview),
                )
        return response(PreferenceResponseV2, current.model_dump())
    except PluginRuntimeError as error:
        return failure(error)
    except Exception:  # noqa: BLE001 - Only safe SDK/validation categories reach UI.
        return failure(PluginRuntimeError("preferencesUnavailable"))


routes = [
    Route("/plugin-runtime/threads/{thread_id}/end", end_task, methods=["POST"]),
    Route("/plugin-runtime/threads/{thread_id}/end", end_task_state, methods=["GET"]),
    Route("/plugin-runtime/packages/{package_id}/maintenance", maintenance, methods=["POST", "PUT"]),
    Route("/plugin-runtime/connectors/{connector_id}/diagnostics/application-info", diagnostic_v2, methods=["POST"]),
    Route("/plugin-runtime/installations/{package_id}", installation, methods=["PUT"]),
    Route(
        "/plugin-runtime/packages/{package_id}/tools", package_tools, methods=["GET"]
    ),
    Route(
        "/plugin-runtime/packages/{package_id}/tool-preferences",
        package_preferences,
        methods=["GET", "PUT"],
    ),
    Route("/plugin-runtime/host-snapshot", host_snapshot, methods=["PUT"]),
    Route("/plugin-runtime/host-snapshot", host_snapshot_receipt, methods=["POST"]),
    Route("/plugin-runtime/status", host_status, methods=["GET"]),
    Route("/plugin-runtime/renew", renew, methods=["POST"]),
    Route("/plugin-runtime/connectors/{connector_id}/drain", drain, methods=["POST"]),
    Route("/plugin-runtime/connectors", connectors, methods=["GET"]),
    Route("/plugin-runtime/connectors/{connector_id}/tools", tools, methods=["GET"]),
    Route(
        "/plugin-runtime/connectors/{connector_id}/tool-preferences",
        update_preferences,
        methods=["PUT"],
    ),
    Route(
        "/plugin-runtime/connectors/{connector_id}/diagnostics/mcp",
        diagnostic,
        methods=["POST"],
    ),
    Route(
        "/plugin-runtime/connectors/{connector_id}/diagnostics/rfem",
        diagnostic,
        methods=["POST"],
    ),
]
