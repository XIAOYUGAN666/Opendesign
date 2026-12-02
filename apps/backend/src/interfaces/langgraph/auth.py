from __future__ import annotations

import os
import re
import json
from collections.abc import Mapping
from dataclasses import replace
from secrets import compare_digest
from typing import Any, NoReturn
from uuid import UUID, uuid4

from langchain_core.messages import BaseMessage, ToolMessage
from langgraph_sdk import Auth

from src.agent.subagents.knowledge_researcher.schemas import KNOWLEDGE_DEPENDENCIES, KNOWLEDGE_SOURCE_REVIEW
from src.agent.runtime.run_config import (
    GRAPH_SCHEMA_VERSION,
    normalize_run_config,
    require_graph_schema_version,
)
from src.interfaces.langgraph.run_requests import RUN_CANCEL_CONTEXT
from src.agent.permission_profile.types import (
    PROFILE_KEY,
    PROFILE_NAMESPACE,
    RUN_PERMISSION_NAMESPACE,
    THREAD_PROFILE_NAMESPACE,
)
from src.agent.workspace.api_client import (
    AgentThreadReadError,
    WorkspaceRuntimeBindingError,
    get_runtime_binding,
    get_thread_metadata,
)
from src.agent.workspace.thread_binding import (
    ThreadBinding,
    ThreadBindingError,
    binding_filter,
    parse_thread_binding,
    validate_ui_patch,
)

VERIFIED_SOURCES_ARTIFACT_KEY = "verified_sources"

auth = Auth()


async def _capture_permission_profile(thread_id, logical_run_id, binding, *, require_existing=False):
    from src.interfaces.langgraph.routes.permission_profile import application_permission_profile_service

    async with application_permission_profile_service() as service:
        return await service.resolve_for_run(
            thread_id, logical_run_id, binding, require_existing=require_existing,
        )


def _validated_runtime_context(kwargs, thread_id=None):
    from pydantic import ValidationError
    from src.agent.runtime.context import AgentRuntimeContext
    from src.agent.middleware.runtime.context import coerce_runtime_context

    # Official Runs.create copies the user's configurable values into context
    # before adding server-reserved keys. Never validate internal config as Context.
    if "context" in kwargs:
        value = kwargs["context"]
        # The official protocol server copies this transport marker into
        # context before Auth; it is not part of the application's Context.
        if isinstance(value, dict):
            # Recognize the emitted wire envelope without importing the
            # Server implementation. Conformance tests use the installed
            # Server constant to detect drift in this exact transport key.
            if "__event_streaming_v2" in value and type(value["__event_streaming_v2"]) is not bool:
                raise ValueError("INVALID_RUNTIME_CONTEXT")
            if "thread_id" in value and (
                thread_id is None or str(value["thread_id"]) != str(thread_id)
            ):
                raise ValueError("INVALID_RUNTIME_CONTEXT")
            if "checkpoint_id" in value:
                checkpoint = value["checkpoint_id"]
                config = kwargs.get("config")
                configurable = config.get("configurable") if isinstance(config, dict) else None
                configured = configurable.get("checkpoint_id") if isinstance(configurable, dict) else None
                try:
                    canonical = str(UUID(checkpoint)) if isinstance(checkpoint, str) else None
                except ValueError:
                    canonical = None
                if canonical is None or canonical != checkpoint or checkpoint != configured:
                    raise ValueError("INVALID_RUNTIME_CONTEXT")
            value = {
                key: item for key, item in value.items()
                if key not in {"__event_streaming_v2", "thread_id", "checkpoint_id"}
            }
    else:
        config = kwargs.get("config") or {}
        if not isinstance(config, dict):
            raise ValueError("INVALID_RUN_CONFIG")
        configurable = config.get("configurable", {})
        if not isinstance(configurable, dict):
            raise ValueError("INVALID_RUN_CONFIG")
        public_keys = set(AgentRuntimeContext.model_fields) | {"web_search_enabled"}
        value = {key: item for key, item in configurable.items() if key in public_keys}
    try:
        return coerce_runtime_context(value)
    except ValidationError:
        raise ValueError("INVALID_RUNTIME_CONTEXT") from None


async def _admit_plugin_scope(thread_id, kwargs, value, binding):
    from src.agent.approvals.state_client import ApprovalStateClient
    from src.agent.permission_profile.repository import PermissionProfileError
    from src.agent.plugins.errors import PluginRuntimeError
    from src.agent.plugins.run_scope import (
        PLUGIN_ADMISSION_KEY,
        PLUGIN_SCOPE_KEY,
        capture_logical_scope,
        get_plugin_runtime_composition,
        release_logical_scope,
        resolve_logical_scope,
        settle_existing_scopes,
    )
    from src.agent.workspace.environment import (
        load_permission_profile_control_environment,
    )

    context = _validated_runtime_context(kwargs, thread_id)
    configurable = kwargs["config"].setdefault("configurable", {})
    metadata = value.get("metadata")
    if metadata is None:
        metadata = {}
        value["metadata"] = metadata
    if not isinstance(metadata, dict):
        raise ValueError("INVALID_RUN_CONFIG")
    command = kwargs.get("command")
    if isinstance(command, Mapping) and "resume" in command:
        pending = await ApprovalStateClient(
            load_permission_profile_control_environment(os.environ)
        ).read_pending(thread_id)
        if pending is None or not pending.effective_run_context.plugin_scope_ref:
            raise PluginRuntimeError("scopeUnavailable")
        effective = pending.effective_run_context
        reference = effective.plugin_scope_ref
        try:
            scope = resolve_logical_scope(reference, thread_id)
        except PluginRuntimeError:
            if effective.native_resume_context is None or (
                reference in get_plugin_runtime_composition().logical_scopes
            ):
                raise
            try:
                profile = await _capture_permission_profile(
                    thread_id, effective.logical_run_id, binding, require_existing=True,
                )
            except PermissionProfileError as error:
                raise PluginRuntimeError("scopeUnavailable") from error
            if (
                profile.workspace_id != effective.workspace_id
                or profile.workspace_binding_version != effective.workspace_binding_version
                or profile.permission_profile != effective.permission_profile
                or profile.permission_profile_revision != effective.permission_profile_revision
                or profile.rules_revision != effective.rules_revision
            ):
                raise PluginRuntimeError("scopeUnavailable")
            scope = await capture_logical_scope(
                thread_id, effective.logical_run_id, web_access_enabled=effective.web_access_enabled,
                tool_limit={}, restored_reference=reference, approval_snapshot=pending,
                native_recovery=True,
            )
            scope = replace(scope, permission_profile=profile, runtime_context=effective.native_resume_context)
            get_plugin_runtime_composition().logical_scopes[reference] = scope
        if (
            scope.logical_run_id != effective.logical_run_id
            or scope.web_access_enabled != effective.web_access_enabled
        ):
            raise PluginRuntimeError("scopeUnavailable")
    else:
        await settle_existing_scopes(thread_id)
        logical_run_id = uuid4()
        profile = await _capture_permission_profile(thread_id, logical_run_id, binding)
        references = ()
        if get_plugin_runtime_composition().local_runtime is not None:
            from src.agent.middleware.factory import _parse_composer_references
            from langchain_core.messages import HumanMessage, convert_to_messages
            from src.agent.middleware.factory import _composer_task_texts

            payload = kwargs.get("input")
            messages = payload.get("messages", []) if isinstance(payload, Mapping) else []
            if isinstance(messages, list):
                try:
                    latest = convert_to_messages(messages)
                except (TypeError, ValueError, NotImplementedError):
                    latest = []
                if latest and isinstance(latest[-1], HumanMessage):
                    references = tuple(dict.fromkeys(
                        identifier for part in _composer_task_texts(latest)
                        for kind, identifier in _parse_composer_references(part) if kind == "plugin"
                    ))
        scope = await capture_logical_scope(
            thread_id, logical_run_id, web_access_enabled=context.web_access_enabled, plugin_references=references,
        )
        try:
            scope = replace(scope, permission_profile=profile, runtime_context=context)
            get_plugin_runtime_composition().logical_scopes[scope.reference] = scope
        except BaseException:
            await release_logical_scope(scope.reference, thread_id)
            raise
    configurable[PLUGIN_SCOPE_KEY] = scope.reference
    # Official admission metadata allows later reconciliation of rejected or
    # unknown acceptance without releasing a prior Thread's active scope.
    metadata[PLUGIN_SCOPE_KEY] = scope.reference
    metadata[
        PLUGIN_ADMISSION_KEY
    ] = get_plugin_runtime_composition().admissions.register(
        scope.reference
    )


def validate_public_plugin_scope(value: Any) -> None:
    """Reject server authority in every writable public envelope."""
    if isinstance(value, Mapping):
        if {
            "plugin_scope_ref",
            "pluginScopeRef",
            "plugin_admission_ref",
            "pluginAdmissionRef",
            "logical_run_id",
            "logicalRunId",
            "effective_run_context",
            "native_permission_grants",
            "dispatch_id",
            "parent_thread_id",
        }.intersection(value):
            raise ValueError("SERVER_PLUGIN_SCOPE_FORBIDDEN")
        for child in value.values():
            validate_public_plugin_scope(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            validate_public_plugin_scope(child)


def validate_client_presentation_state(state: Any) -> None:
    """Server presentation facts cannot be seeded through writable graph input."""
    if isinstance(state, Mapping):
        if {
            "ui", "structured_response", "full_knowledge_delivery", "collaboration_stream_error",
            "collaboration_approval_resume", VERIFIED_SOURCES_ARTIFACT_KEY,
        }.intersection(
            state
        ):
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")
        messages = state.get("messages") or ()
    else:
        messages = state if isinstance(state, (list, tuple)) else ()
    if isinstance(messages, (Mapping, BaseMessage)):
        messages = [messages]
    if not isinstance(messages, (list, tuple)):
        return  # The official input validator owns malformed message shapes.
    for message in messages:
        fields = message
        if isinstance(message, Mapping) and message.get("type") == "constructor":
            fields = message.get("kwargs")
        metadata = (
            fields.response_metadata if isinstance(fields, BaseMessage)
            else fields.get("response_metadata") if isinstance(fields, Mapping)
            else None
        )
        if isinstance(metadata, Mapping) and {
            KNOWLEDGE_DEPENDENCIES, KNOWLEDGE_SOURCE_REVIEW, "knowledgeAsyncTaskId",
            "collaboration_sample", "collaboration_superseded",
        }.intersection(metadata):
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")
        additional = (
            fields.additional_kwargs if isinstance(fields, BaseMessage)
            else fields.get("additional_kwargs") if isinstance(fields, Mapping) else None
        )
        if isinstance(additional, Mapping) and {"collaboration_history", "collaboration_mail", "user_input_reply"}.intersection(additional):
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")
        artifact = (
            message.artifact
            if isinstance(message, BaseMessage) and hasattr(message, "artifact")
            else message.get("artifact")
            if isinstance(message, Mapping)
            else None
        )
        if isinstance(artifact, Mapping) and VERIFIED_SOURCES_ARTIFACT_KEY in artifact:
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")
        if isinstance(message, ToolMessage):
            content = message.content
        elif isinstance(message, Mapping) and (
            message.get("type") == "tool" or message.get("role") == "tool"
        ):
            content = message.get("content")
        elif isinstance(message, Mapping) and message.get("type") == "constructor":
            fields = message.get("kwargs")
            content = fields.get("content") if isinstance(fields, Mapping) else None
        else:
            content = None
        if isinstance(content, str) and len(content) <= 128_000:
            try:
                packet = json.loads(content)
            except ValueError:
                continue
            if isinstance(packet, Mapping) and packet.get("kind") in {"knowledge_context", "knowledge_delivery"}:
                raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")


def validate_public_stream_mode(mode: Any) -> None:
    if mode is None:
        return
    modes = [mode] if isinstance(mode, str) else mode
    # Native v2 uses these public domain modes too. events/debug are raw paths.
    allowed = {
        "values",
        "updates",
        "messages",
        "messages-tuple",
        "custom",
        "tools",
        "lifecycle",
        "tasks",
        "checkpoints",
    }
    if (
        not isinstance(modes, list)
        or not modes
        or any(not isinstance(item, str) or item not in allowed for item in modes)
    ):
        raise ValueError("INVALID_PUBLIC_STREAM_MODE")


def _bearer_token(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        return ""
    scheme, separator, token = authorization.partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not token
        or token != token.strip()
        or " " in token
    ):
        return ""
    return token


@auth.authenticate
async def authenticate(authorization: str | None = None) -> Auth.types.MinimalUserDict:
    supplied = _bearer_token(authorization)
    ui_token = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
    if ui_token and compare_digest(supplied, ui_token):
        return {
            "identity": "ui",
            "permissions": ["threads:ui", "plugin-runtime:ui"],
        }
    runtime_token = os.environ.get("AGENT_SERVER_RUNTIME_TOKEN", "")
    if runtime_token and compare_digest(supplied, runtime_token):
        return {
            "identity": "runtime",
            "permissions": [
                "workspace-runtime:reconcile",
            ],
        }
    control_token = os.environ.get("AGENT_SERVER_CONTROL_TOKEN", "")
    if control_token and compare_digest(supplied, control_token):
        return {"identity": "control", "permissions": ["permission-profile:control"]}
    raise Auth.exceptions.HTTPException(
        status_code=401,
        detail="Unauthorized",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _role(ctx: Auth.types.AuthContext) -> str:
    return str(ctx.user.identity)


def _raise_thread_error(error: ThreadBindingError) -> None:
    raise Auth.exceptions.HTTPException(
        status_code=409 if error.code == "WORKSPACE_BINDING_IMMUTABLE" else 422,
        detail=error.code,
    )


def _raise_workspace_error(error: WorkspaceRuntimeBindingError) -> None:
    raise Auth.exceptions.HTTPException(
        status_code=error.status_code if error.status_code in {404, 409} else 503,
        detail=error.category,
    )


def _raise_thread_read_error(error: AgentThreadReadError) -> NoReturn:
    raise Auth.exceptions.HTTPException(
        status_code=error.status_code if error.status_code in {404, 409} else 503,
        detail=error.category,
    )


async def _revalidate_binding(binding: ThreadBinding) -> None:
    try:
        runtime_binding = await get_runtime_binding(
            binding.workspace_id,
            binding.workspace_binding_version,
        )
    except WorkspaceRuntimeBindingError as error:
        _raise_workspace_error(error)
    if (
        runtime_binding.workspace_id != binding.workspace_id
        or runtime_binding.workspace_binding_version
        != binding.workspace_binding_version
    ):
        raise Auth.exceptions.HTTPException(
            status_code=409,
            detail="WORKSPACE_BINDING_CHANGED",
        )


async def _read_thread_metadata(thread_id: UUID) -> dict[str, Any]:
    try:
        return await get_thread_metadata(thread_id)
    except AgentThreadReadError as error:
        _raise_thread_read_error(error)


async def _bound_thread_metadata(
    thread_id: UUID,
) -> tuple[dict[str, Any], ThreadBinding]:
    metadata = await _read_thread_metadata(thread_id)
    try:
        binding = parse_thread_binding(metadata, allow_extra_keys=True)
    except ThreadBindingError as error:
        _raise_thread_error(error)
    return metadata, binding


def _require_execution_version(metadata: dict[str, Any]) -> None:
    try:
        require_graph_schema_version(metadata)
    except ValueError as error:
        raise Auth.exceptions.HTTPException(
            status_code=409, detail=str(error)
        ) from error


@auth.on
async def deny_all(ctx: Auth.types.AuthContext, value: Any) -> bool:
    del ctx, value
    return False


@auth.on.threads.search
async def allow_thread_search(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.search.value
):
    if _role(ctx) == "runtime":
        # Official Runs.search emits ThreadsSearch(thread_id=...), distinct from
        # unbounded Threads.search. Keep runtime reconciliation Thread-bound.
        thread_id = value.get("thread_id")
        if not isinstance(thread_id, UUID) or value.get("metadata") not in (None, {}):
            return False
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        return binding_filter(binding)
    if _role(ctx) != "ui":
        return False
    return {"graph_id": "agent"}


@auth.on.threads.read
async def allow_thread_read(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.read.value
):
    del value
    if _role(ctx) not in {"ui", "runtime"}:
        return False
    return {"graph_id": "agent"}


@auth.on.threads.create
async def allow_thread_create(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.create.value
):
    if _role(ctx) != "ui":
        return False
    try:
        binding = parse_thread_binding(value.get("metadata"))
    except ThreadBindingError as error:
        _raise_thread_error(error)
    await _revalidate_binding(binding)
    # The official Threads.put contract keeps this metadata object through auth
    # and persists it afterwards. Clients cannot submit this key themselves.
    value["metadata"]["graph_schema_version"] = GRAPH_SCHEMA_VERSION
    return binding_filter(binding)


@auth.on.threads.update
async def allow_thread_update(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.update.value
):
    from src.interfaces.langgraph.approval_resume import END_WRITE_CONTEXT

    if value.get("action") is not None:
        marker = RUN_CANCEL_CONTEXT.get()
        thread_id = value.get("thread_id")
        metadata = value.get("metadata")
        if (
            _role(ctx) != "ui"
            or marker is None
            or marker[0] != thread_id
            or value.get("action") != "interrupt"
            or not isinstance(metadata, dict)
            or set(metadata) != {"run_ids", "status"}
            or metadata["run_ids"] != [marker[1]]
            or metadata["status"] is not None
        ):
            return False
        current, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(current)
        await _revalidate_binding(binding)
        return binding_filter(binding)
    if "metadata" not in value:
        if _role(ctx) != "runtime" or END_WRITE_CONTEXT.get() != value.get("thread_id"):
            return False
        thread_id = value.get("thread_id")
        if not isinstance(thread_id, UUID):
            return False
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        return binding_filter(binding)
    if _role(ctx) != "ui":
        return False
    thread_id = value.get("thread_id")
    if not isinstance(thread_id, UUID):
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_THREAD_ID")
    patch = value.get("metadata") or {}
    try:
        validate_ui_patch(patch)
    except ThreadBindingError as error:
        _raise_thread_error(error)
    _, binding = await _bound_thread_metadata(thread_id)
    return binding_filter(binding)


@auth.on.threads.delete
async def allow_thread_delete(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.delete.value
):
    if _role(ctx) != "ui":
        return False
    thread_id = value.get("thread_id")
    if not isinstance(thread_id, UUID):
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_THREAD_ID")
    _, binding = await _bound_thread_metadata(thread_id)
    return binding_filter(binding)


@auth.on.threads.create_run
async def deny_thread_run(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.create_run.value
):
    if _role(ctx) != "ui":
        return False
    thread_id = value.get("thread_id")
    if not isinstance(thread_id, UUID):
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_THREAD_ID")
    metadata, binding = await _bound_thread_metadata(thread_id)
    _require_execution_version(metadata)
    await _revalidate_binding(binding)
    kwargs = value.get("kwargs")
    if not isinstance(kwargs, dict):
        raise Auth.exceptions.HTTPException(
            status_code=422, detail="INVALID_RUN_CONFIG"
        )
    try:
        validate_public_plugin_scope(kwargs)
        validate_public_plugin_scope(value.get("metadata"))
        validate_client_presentation_state(kwargs.get("input"))
        command = kwargs.get("command")
        if isinstance(command, Mapping):
            validate_client_presentation_state(command.get("update"))
        validate_public_stream_mode(kwargs.get("stream_mode"))
        _validated_runtime_context(kwargs, thread_id)
    except ValueError as error:
        raise Auth.exceptions.HTTPException(
            status_code=422, detail=str(error)
        ) from error
    config = kwargs.setdefault("config", {})
    try:
        normalized = normalize_run_config(config)
    except ValueError as error:
        raise Auth.exceptions.HTTPException(
            status_code=422, detail=str(error)
        ) from error
    # Runs.put retains this reference before calling auth; replacing only the
    # kwargs field would leave its earlier config reference unsanitized.
    if isinstance(config, dict):
        config.update(normalized)
    else:
        kwargs["config"] = normalized
    try:
        await _admit_plugin_scope(thread_id, kwargs, value, binding)
    except Exception as error:
        category = getattr(error, "category", "scopePreparationUnavailable")
        raise Auth.exceptions.HTTPException(status_code=409, detail=category) from None
    return binding_filter(binding)


@auth.on.store
async def deny_store(ctx: Auth.types.AuthContext, value: Auth.types.on.store.value):
    del ctx, value
    return False


@auth.on.store(actions=("get", "search", "put"))
async def allow_workspace_runtime_store(
    ctx: Auth.types.AuthContext,
    value: Auth.types.on.store.value,
) -> bool:
    """Grant runtime owned records and exact bound-thread ExecutionAttempt reads."""

    namespace = value.get("namespace")
    candidate_namespace = tuple(namespace or ())
    if candidate_namespace[:1] == ("task-sessions",):
        action = getattr(ctx, "action", None)
        if (
            _role(ctx) not in {"ui", "runtime"}
            or action not in {"get", "search"}
            or len(candidate_namespace) != 2
        ):
            return False
        if action == "get" and (
            not isinstance(value.get("key"), str)
            or not re.fullmatch(
                r"(?:summary|transcript):[0-9a-f-]{36}:.{1,512}", value["key"]
            )
        ):
            return False
        if action == "search" and value.get("filter") != {"kind": "summary"}:
            return False
        try:
            thread_id = UUID(candidate_namespace[1])
            if str(thread_id) != candidate_namespace[1]:
                return False
            metadata, binding = await _bound_thread_metadata(thread_id)
            _require_execution_version(metadata)
            await _revalidate_binding(binding)
        except (ValueError, TypeError, Auth.exceptions.HTTPException):
            return False
        return True
    if _role(ctx) != "runtime":
        return False
    from src.agent.approvals.gate import ATTEMPT_NAMESPACE

    candidate_namespace = tuple(namespace or ())
    if candidate_namespace[:2] == ATTEMPT_NAMESPACE:
        action = getattr(ctx, "action", None)
        if action not in {"get", "search"} or len(candidate_namespace) != 3:
            return False
        if action == "get" and (
            not isinstance(value.get("key"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", value["key"])
        ):
            return False
        try:
            thread_id = UUID(candidate_namespace[2])
            if str(thread_id) != candidate_namespace[2]:
                return False
            metadata, binding = await _bound_thread_metadata(thread_id)
            _require_execution_version(metadata)
            await _revalidate_binding(binding)
        except (ValueError, TypeError, Auth.exceptions.HTTPException):
            return False
        return True
    if getattr(ctx, "action", None) in {"get", "put"}:
        from src.agent.permission_profile.rules import WORKSPACE_RULES_NAMESPACE

        key = value.get("key")
        if candidate_namespace == PROFILE_NAMESPACE:
            return key == PROFILE_KEY
        try:
            if isinstance(key, str) and str(UUID(key)) == key:
                if candidate_namespace in {THREAD_PROFILE_NAMESPACE, WORKSPACE_RULES_NAMESPACE}:
                    return True
                if candidate_namespace[:-1] == RUN_PERMISSION_NAMESPACE:
                    thread = candidate_namespace[-1]
                    return str(UUID(thread)) == thread
        except (TypeError, ValueError, AttributeError):
            return False
    return False
