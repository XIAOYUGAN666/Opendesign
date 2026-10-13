from __future__ import annotations

import os
import re
from secrets import compare_digest
from typing import Any
from collections.abc import Mapping
from uuid import UUID

from langgraph_sdk import Auth
from langchain_core.messages import BaseMessage
from app.agent.params.middleware.knowledge_citations.contract import VERIFIED_SOURCES_ARTIFACT_KEY
from app.agent.run_config import GRAPH_SCHEMA_VERSION, normalize_run_config, require_graph_schema_version

from app.permission_profile.types import PROFILE_KEY, PROFILE_NAMESPACE
from app.workspace_runtime.sandbox.repository import SANDBOX_MAPPING_NAMESPACE
from app.workspaces.api_client import (
    AgentThreadReadError,
    WorkspaceRuntimeBindingError,
    get_runtime_binding,
    get_thread_metadata,
)
from app.workspaces.thread_binding import (
    ThreadBinding,
    ThreadBindingError,
    binding_filter,
    parse_thread_binding,
    validate_ui_patch,
)

auth = Auth()


def validate_client_presentation_state(state: Any) -> None:
    """Server presentation facts cannot be seeded through writable graph input."""
    if isinstance(state, Mapping):
        if {"ui", "structured_response", VERIFIED_SOURCES_ARTIFACT_KEY}.intersection(state):
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")
        messages = state.get("messages") or ()
    else:
        messages = state if isinstance(state, (list, tuple)) else ()
    if isinstance(messages, (Mapping, BaseMessage)):
        messages = [messages]
    if not isinstance(messages, (list, tuple)):
        return  # The official input validator owns malformed message shapes.
    for message in messages:
        artifact = message.artifact if isinstance(message, BaseMessage) and hasattr(message, "artifact") else message.get("artifact") if isinstance(message, Mapping) else None
        if isinstance(artifact, Mapping) and VERIFIED_SOURCES_ARTIFACT_KEY in artifact:
            raise ValueError("SERVER_PRESENTATION_STATE_FORBIDDEN")


def validate_public_stream_mode(mode: Any) -> None:
    if mode is None:
        return
    modes = [mode] if isinstance(mode, str) else mode
    # Native v2 uses these public domain modes too. events/debug are raw paths.
    allowed = {"values", "updates", "messages", "messages-tuple", "custom", "tools", "lifecycle", "tasks", "checkpoints"}
    if not isinstance(modes, list) or not modes or any(not isinstance(item, str) or item not in allowed for item in modes):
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
        return {"identity": "ui", "permissions": ["threads:ui", "plugin-runtime:ui", "skill-runtime:ui"]}
    runtime_token = os.environ.get("AGENT_SERVER_RUNTIME_TOKEN", "")
    if runtime_token and compare_digest(supplied, runtime_token):
        return {"identity": "runtime", "permissions": ["workspace-runtime:reconcile", "plugin-runtime:host", "skill-runtime:host"]}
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


def _raise_thread_read_error(error: AgentThreadReadError) -> None:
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


async def _bound_thread_metadata(
    thread_id: UUID,
) -> tuple[dict[str, Any], ThreadBinding]:
    try:
        metadata = await get_thread_metadata(thread_id)
    except AgentThreadReadError as error:
        _raise_thread_read_error(error)
    try:
        binding = parse_thread_binding(metadata, allow_extra_keys=True)
    except ThreadBindingError as error:
        _raise_thread_error(error)
    return metadata, binding


def _require_execution_version(metadata: dict[str, Any]) -> None:
    try:
        require_graph_schema_version(metadata)
    except ValueError as error:
        raise Auth.exceptions.HTTPException(status_code=409, detail=str(error)) from error


@auth.on
async def deny_all(ctx: Auth.types.AuthContext, value: Any) -> bool:
    del ctx, value
    return False


@auth.on.threads.search
async def allow_thread_search(
    ctx: Auth.types.AuthContext, value: Auth.types.on.threads.search.value
):
    del value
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
    metadata, binding = await _bound_thread_metadata(thread_id)
    # Official state update/bulk hooks pass only thread_id, whereas metadata
    # patches explicitly pass metadata. State writes require the current graph schema.
    if "metadata" not in value:
        _require_execution_version(metadata)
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
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_RUN_CONFIG")
    try:
        validate_client_presentation_state(kwargs.get("input"))
        command = kwargs.get("command")
        if isinstance(command, Mapping):
            validate_client_presentation_state(command.get("update"))
        validate_public_stream_mode(kwargs.get("stream_mode"))
    except ValueError as error:
        raise Auth.exceptions.HTTPException(status_code=422, detail=str(error)) from error
    config = kwargs.setdefault("config", {})
    try:
        normalized = normalize_run_config(config)
    except ValueError as error:
        raise Auth.exceptions.HTTPException(status_code=422, detail=str(error)) from error
    # Runs.put retains this reference before calling auth; replacing only the
    # kwargs field would leave its earlier config reference unsanitized.
    if isinstance(config, dict):
        config.update(normalized)
    else:
        kwargs["config"] = normalized
    if not os.environ.get("E2B_API_KEY", ""):
        raise Auth.exceptions.HTTPException(
            status_code=503, detail="E2B_CREDENTIAL_MISSING"
        )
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
    """Grant runtime only the sandbox mapping and exact global profile record."""

    namespace = value.get("namespace")
    if _role(ctx) != "runtime":
        return False
    if tuple(namespace or ()) == SANDBOX_MAPPING_NAMESPACE:
        return True
    if tuple(namespace or ()) == ("plugin-runtime", "tool-preferences"):
        from app.agent.plugin_runtime.preferences import is_stable_preference_key

        key = value.get("key")
        return is_stable_preference_key(key) or (
            isinstance(key, str) and re.fullmatch(r"ci_[0-9a-f]{32}", key) is not None
        )
    return (
        tuple(namespace or ()) == PROFILE_NAMESPACE and value.get("key") == PROFILE_KEY
    )
