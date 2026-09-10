from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import httpx
from langgraph_sdk import get_client

from app.projects.api_client import (
    ProjectRuntimeBindingError,
    ensure_legacy_default_project,
)


MIGRATION_NAMESPACE = ("migrations", "thread-project-bindings")
MIGRATION_KEY = "current"
SCHEMA_VERSION = 1
PAGE_SIZE = 50
_PROCESS_LOCK: asyncio.Lock | None = None


def _lock() -> asyncio.Lock:
    global _PROCESS_LOCK
    if _PROCESS_LOCK is None:
        _PROCESS_LOCK = asyncio.Lock()
    return _PROCESS_LOCK


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _new_status() -> dict[str, Any]:
    timestamp = _now()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "status": "idle",
        "legacyProjectId": None,
        "cursor": 0,
        "scannedCount": 0,
        "migratedCount": 0,
        "skippedCount": 0,
        "remainingCount": 0,
        "lastErrorCode": None,
        "startedAt": None,
        "updatedAt": timestamp,
        "completedAt": None,
    }


def _item_value(item: object) -> object:
    if isinstance(item, Mapping):
        return item.get("value")
    return getattr(item, "value", None)


def _valid_counter(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _validate_status(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("migration status must be an object")
    expected = set(_new_status())
    if set(value) != expected or value.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError("migration status schema is unsupported")
    if value.get("status") not in {"idle", "running", "failed", "complete"}:
        raise ValueError("migration status value is unsupported")
    for field in (
        "cursor",
        "scannedCount",
        "migratedCount",
        "skippedCount",
        "remainingCount",
    ):
        if not _valid_counter(value.get(field)):
            raise ValueError("migration status counter is invalid")
    for field in ("legacyProjectId", "lastErrorCode", "startedAt", "completedAt"):
        if value.get(field) is not None and not isinstance(value.get(field), str):
            raise ValueError("migration status field is invalid")
    if not isinstance(value.get("updatedAt"), str):
        raise ValueError("migration status updatedAt is invalid")
    return dict(value)


def _safe_error_code(error: BaseException) -> str:
    if isinstance(error, ProjectRuntimeBindingError):
        if error.category in {
            "PROJECT_NOT_FOUND",
            "PROJECT_UNAVAILABLE",
            "PROJECT_ARCHIVED",
            "WORKSPACE_BINDING_CHANGED",
        }:
            return error.category
        return "API_SERVER_UNAVAILABLE"
    if isinstance(error, (httpx.HTTPError, OSError, TimeoutError)):
        return "AGENT_SERVER_UNAVAILABLE"
    return "MIGRATION_FAILED"


def _migration_client():
    url = os.environ.get("AGENT_SERVER_URL", "").strip()
    token = os.environ.get("AGENT_SERVER_MIGRATION_TOKEN", "")
    if not url or not token:
        raise RuntimeError("migration credentials are unavailable")
    return get_client(url=url, headers={"Authorization": f"Bearer {token}"})


async def _load_status(client: Any) -> dict[str, Any]:
    item = await client.store.get_item(MIGRATION_NAMESPACE, MIGRATION_KEY)
    value = _item_value(item)
    if value is None:
        return _new_status()
    return _validate_status(value)


async def _save_status(client: Any, status: dict[str, Any]) -> None:
    status["updatedAt"] = _now()
    await client.store.put_item(MIGRATION_NAMESPACE, MIGRATION_KEY, status)


async def _search_page(client: Any, offset: int) -> list[Mapping[str, Any]]:
    page = await client.threads.search(
        metadata={"graph_id": "agent"},
        limit=PAGE_SIZE,
        offset=offset,
        sort_by="created_at",
        sort_order="asc",
    )
    return [thread for thread in page if isinstance(thread, Mapping)]


async def _migrate_page(
    client: Any,
    page: list[Mapping[str, Any]],
    status: dict[str, Any],
    *,
    project_id: str,
    binding_version: int,
) -> None:
    for thread in page:
        status["scannedCount"] += 1
        metadata = thread.get("metadata")
        thread_id = thread.get("thread_id")
        if not isinstance(metadata, Mapping) or not isinstance(thread_id, str):
            raise ValueError("migration thread row is invalid")
        if "project_id" in metadata:
            status["skippedCount"] += 1
            continue
        await client.threads.update(
            thread_id,
            metadata={
                "project_id": project_id,
                "workspace_binding_version": binding_version,
            },
        )
        status["migratedCount"] += 1


async def _scan_from_cursor(
    client: Any,
    status: dict[str, Any],
    *,
    project_id: str,
    binding_version: int,
) -> None:
    offset = int(status["cursor"])
    while True:
        page = await _search_page(client, offset)
        if not page:
            return
        await _migrate_page(
            client,
            page,
            status,
            project_id=project_id,
            binding_version=binding_version,
        )
        offset += len(page)
        status["cursor"] = offset
        await _save_status(client, status)
        if len(page) < PAGE_SIZE:
            return


async def _rescan_orphans(
    client: Any,
    status: dict[str, Any],
    *,
    project_id: str,
    binding_version: int,
) -> int:
    offset = 0
    while True:
        page = await _search_page(client, offset)
        if not page:
            break
        await _migrate_page(
            client,
            page,
            status,
            project_id=project_id,
            binding_version=binding_version,
        )
        offset += len(page)
        status["cursor"] = 0
        await _save_status(client, status)
        if len(page) < PAGE_SIZE:
            break

    offset = 0
    remaining = 0
    while True:
        page = await _search_page(client, offset)
        if not page:
            break
        remaining += sum(
            1
            for thread in page
            if isinstance(thread.get("metadata"), Mapping)
            and "project_id" not in thread["metadata"]
        )
        offset += len(page)
        if len(page) < PAGE_SIZE:
            break
    return remaining


async def run_thread_project_migration() -> dict[str, Any]:
    """Run or resume the idempotent legacy Thread binding migration."""

    async with _lock():
        status = _new_status()
        try:
            async with _migration_client() as client:
                try:
                    status = await _load_status(client)
                except Exception as error:
                    status["status"] = "failed"
                    status["lastErrorCode"] = "MIGRATION_STATE_INVALID"
                    status["updatedAt"] = _now()
                    return status

                try:
                    project = await ensure_legacy_default_project()
                    status["legacyProjectId"] = str(project.project_id)
                    status["status"] = "running"
                    status["lastErrorCode"] = None
                    status["completedAt"] = None
                    if status["startedAt"] is None:
                        status["startedAt"] = _now()
                    await _save_status(client, status)

                    await _scan_from_cursor(
                        client,
                        status,
                        project_id=str(project.project_id),
                        binding_version=project.binding_version,
                    )
                    remaining = await _rescan_orphans(
                        client,
                        status,
                        project_id=str(project.project_id),
                        binding_version=project.binding_version,
                    )
                    status["remainingCount"] = remaining
                    if remaining:
                        status["status"] = "failed"
                        status["lastErrorCode"] = "MIGRATION_ORPHANS_REMAIN"
                        await _save_status(client, status)
                        return status
                    status["status"] = "complete"
                    status["cursor"] = 0
                    status["completedAt"] = _now()
                    await _save_status(client, status)
                    return status
                except Exception as error:
                    status["status"] = "failed"
                    status["lastErrorCode"] = _safe_error_code(error)
                    await _save_status(client, status)
                    return status
        except Exception as error:
            status["status"] = "failed"
            status["lastErrorCode"] = _safe_error_code(error)
            return status


async def get_thread_project_migration_status() -> dict[str, Any]:
    try:
        async with _migration_client() as client:
            return await _load_status(client)
    except Exception:
        status = _new_status()
        status["status"] = "failed"
        status["lastErrorCode"] = "MIGRATION_STATUS_UNAVAILABLE"
        return status
