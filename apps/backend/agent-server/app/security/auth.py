from __future__ import annotations

import os
from secrets import compare_digest
from typing import Any
from uuid import UUID

from langgraph_sdk import Auth

from app.projects.api_client import (
    AgentThreadReadError,
    ProjectRuntimeBindingError,
    get_runtime_binding,
    get_thread_metadata,
)
from app.projects.thread_binding import (
    ThreadBinding,
    ThreadBindingError,
    assert_binding_unchanged,
    binding_filter,
    parse_thread_binding,
    validate_migration_patch,
    validate_ui_patch,
)


MIGRATION_NAMESPACE = ("migrations", "thread-project-bindings")

auth = Auth()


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
    migration_token = os.environ.get("AGENT_SERVER_MIGRATION_TOKEN", "")
    ui_match = compare_digest(supplied, ui_token)
    migration_match = compare_digest(supplied, migration_token)
    if ui_match and not migration_match:
        return {"identity": "ui", "permissions": ["threads:ui"]}
    if migration_match and not ui_match:
        return {"identity": "migration", "permissions": ["threads:migration"]}
    raise Auth.exceptions.HTTPException(
        status_code=401,
        detail="Unauthorized",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _role(ctx: Auth.types.AuthContext) -> str:
    return str(ctx.user.identity)


def _raise_thread_error(error: ThreadBindingError) -> None:
    raise Auth.exceptions.HTTPException(
        status_code=409 if error.code == "PROJECT_BINDING_IMMUTABLE" else 422,
        detail=error.code,
    )


def _raise_project_error(error: ProjectRuntimeBindingError) -> None:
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
            binding.project_id,
            binding.workspace_binding_version,
        )
    except ProjectRuntimeBindingError as error:
        _raise_project_error(error)
    if (
        runtime_binding.project_id != binding.project_id
        or runtime_binding.workspace_binding_version != binding.workspace_binding_version
    ):
        raise Auth.exceptions.HTTPException(
            status_code=409,
            detail="WORKSPACE_BINDING_CHANGED",
        )


async def _bound_thread_metadata(thread_id: UUID, *, role: str) -> tuple[dict[str, Any], ThreadBinding]:
    try:
        metadata = await get_thread_metadata(thread_id, role=role)
    except AgentThreadReadError as error:
        _raise_thread_read_error(error)
    try:
        binding = parse_thread_binding(metadata, allow_extra_keys=True)
    except ThreadBindingError as error:
        raise Auth.exceptions.HTTPException(
            status_code=409,
            detail="MIGRATION_IN_PROGRESS",
        ) from error
    if metadata.get("migration_state") == "pending":
        raise Auth.exceptions.HTTPException(
            status_code=409,
            detail="MIGRATION_IN_PROGRESS",
        )
    return metadata, binding


async def _thread_metadata(thread_id: UUID, *, role: str) -> dict[str, Any]:
    try:
        return await get_thread_metadata(thread_id, role=role)
    except AgentThreadReadError as error:
        _raise_thread_read_error(error)
    raise AssertionError("unreachable")


@auth.on
async def deny_all(ctx: Auth.types.AuthContext, value: Any) -> bool:
    del ctx, value
    return False


@auth.on.threads.search
async def allow_thread_search(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.search.value):
    del value
    if _role(ctx) not in {"ui", "migration"}:
        return False
    return {"graph_id": "agent"}


@auth.on.threads.read
async def allow_thread_read(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.read.value):
    del value
    if _role(ctx) not in {"ui", "migration"}:
        return False
    return {"graph_id": "agent"}


@auth.on.threads.create
async def allow_thread_create(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.create.value):
    if _role(ctx) != "ui":
        return False
    try:
        binding = parse_thread_binding(value.get("metadata"))
    except ThreadBindingError as error:
        _raise_thread_error(error)
    await _revalidate_binding(binding)
    return binding_filter(binding)


@auth.on.threads.update
async def allow_thread_update(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.update.value):
    role = _role(ctx)
    thread_id = value.get("thread_id")
    if not isinstance(thread_id, UUID):
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_THREAD_ID")
    patch = value.get("metadata") or {}
    if role == "ui":
        try:
            validate_ui_patch(patch)
        except ThreadBindingError as error:
            _raise_thread_error(error)
        _, binding = await _bound_thread_metadata(thread_id, role="ui")
        return binding_filter(binding)
    if role == "migration":
        try:
            attempted_binding = validate_migration_patch(patch)
            existing_metadata = await _thread_metadata(
                thread_id,
                role="migration",
            )
            existing_binding = (
                parse_thread_binding(existing_metadata, allow_extra_keys=True)
                if "project_id" in existing_metadata
                else None
            )
        except ThreadBindingError as error:
            _raise_thread_error(error)
        if existing_binding is not None:
            try:
                assert_binding_unchanged(existing_metadata, attempted_binding)
            except ThreadBindingError as error:
                _raise_thread_error(error)
            return binding_filter(existing_binding)
        await _revalidate_binding(attempted_binding)
        return {"graph_id": "agent"}
    return False


@auth.on.threads.delete
async def allow_thread_delete(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.delete.value):
    if _role(ctx) != "ui":
        return False
    thread_id = value.get("thread_id")
    if not isinstance(thread_id, UUID):
        raise Auth.exceptions.HTTPException(status_code=422, detail="INVALID_THREAD_ID")
    _, binding = await _bound_thread_metadata(thread_id, role="ui")
    return binding_filter(binding)


@auth.on.threads.create_run
async def deny_thread_run(ctx: Auth.types.AuthContext, value: Auth.types.on.threads.create_run.value):
    del value
    if _role(ctx) == "ui":
        raise Auth.exceptions.HTTPException(status_code=503, detail="E2B_UNAVAILABLE")
    return False


@auth.on.store
async def deny_store(ctx: Auth.types.AuthContext, value: Auth.types.on.store.value):
    if _role(ctx) != "migration":
        return False
    namespace = value.get("namespace")
    if tuple(namespace or ()) != MIGRATION_NAMESPACE:
        return False
    return True
