from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from scripts.migrate_approval_store import (
    LEGACY_SETTINGS_NAMESPACE,
    LEGACY_TOOLS_NAMESPACE_PREFIX,
    SETTINGS_KEY,
    TARGET_SETTINGS_NAMESPACE,
    TARGET_TOOLS_NAMESPACE_PREFIX,
    MigrationConflictError,
    migrate,
)


class FakeStore:
    def __init__(self) -> None:
        self.items: dict[tuple[tuple[str, ...], str], dict[str, Any]] = {}
        self.put_calls: list[tuple[tuple[str, ...], str, dict[str, Any], object]] = []
        self.search_calls: list[tuple[tuple[str, ...], int, int]] = []

    def seed(
        self, namespace: Sequence[str], key: str, value: Mapping[str, Any]
    ) -> None:
        self.items[(tuple(namespace), key)] = dict(value)

    def search_items(
        self, namespace_prefix: Sequence[str], /, *, limit: int, offset: int
    ) -> dict[str, list[dict[str, Any]]]:
        prefix = tuple(namespace_prefix)
        self.search_calls.append((prefix, limit, offset))
        matches = [
            {
                "namespace": list(namespace),
                "key": key,
                "value": value,
            }
            for (namespace, key), value in sorted(self.items.items())
            if namespace[: len(prefix)] == prefix
        ]
        return {"items": matches[offset : offset + limit]}

    def put_item(
        self,
        namespace: Sequence[str],
        /,
        key: str,
        value: Mapping[str, Any],
        *,
        index: object,
    ) -> None:
        namespace_tuple = tuple(namespace)
        value_copy = dict(value)
        self.put_calls.append((namespace_tuple, key, value_copy, index))
        self.items[(namespace_tuple, key)] = value_copy


def test_dry_run_reports_copy_without_writing_and_apply_preserves_source() -> None:
    store = FakeStore()
    source_value = {"schema_version": 1, "default_mode": "manual"}
    store.seed(LEGACY_SETTINGS_NAMESPACE, SETTINGS_KEY, source_value)

    dry_run = migrate(store, apply=False)

    assert dry_run.to_copy == 1
    assert dry_run.skipped == 0
    assert store.put_calls == []
    assert store.items[(LEGACY_SETTINGS_NAMESPACE, SETTINGS_KEY)] == source_value

    applied = migrate(store, apply=True)

    assert applied.to_copy == 1
    assert store.put_calls == [
        (TARGET_SETTINGS_NAMESPACE, SETTINGS_KEY, source_value, False)
    ]
    assert store.items[(LEGACY_SETTINGS_NAMESPACE, SETTINGS_KEY)] == source_value
    assert store.items[(TARGET_SETTINGS_NAMESPACE, SETTINGS_KEY)] == source_value


def test_identical_target_is_skipped_and_tool_namespaces_are_mapped() -> None:
    store = FakeStore()
    settings = {"schema_version": 1, "default_mode": "auto"}
    policy = {"schema_version": 1, "policy": "ask"}
    connector_id = "ci_0123456789abcdef0123456789abcdef"
    store.seed(LEGACY_SETTINGS_NAMESPACE, SETTINGS_KEY, settings)
    store.seed(TARGET_SETTINGS_NAMESPACE, SETTINGS_KEY, settings)
    store.seed(
        (*LEGACY_TOOLS_NAMESPACE_PREFIX, connector_id),
        "run_rfem_script",
        policy,
    )

    result = migrate(store, apply=True)

    assert result.to_copy == 1
    assert result.skipped == 1
    assert store.items[
        ((*TARGET_TOOLS_NAMESPACE_PREFIX, connector_id), "run_rfem_script")
    ] == policy


def test_conflicting_target_stops_before_any_write() -> None:
    store = FakeStore()
    store.seed(
        LEGACY_SETTINGS_NAMESPACE,
        SETTINGS_KEY,
        {"schema_version": 1, "default_mode": "manual"},
    )
    store.seed(
        TARGET_SETTINGS_NAMESPACE,
        SETTINGS_KEY,
        {"schema_version": 1, "default_mode": "skip"},
    )

    with pytest.raises(MigrationConflictError, match="approval/settings"):
        migrate(store, apply=True)

    assert store.put_calls == []


def test_searches_all_pages_before_copying() -> None:
    store = FakeStore()
    connector_id = "ci_0123456789abcdef0123456789abcdef"
    source_namespace = (*LEGACY_TOOLS_NAMESPACE_PREFIX, connector_id)
    for index in range(101):
        store.seed(
            source_namespace,
            f"tool-{index:03d}",
            {"schema_version": 1, "policy": "ask"},
        )

    result = migrate(store, apply=False)

    assert result.to_copy == 101
    assert (LEGACY_TOOLS_NAMESPACE_PREFIX, 100, 0) in store.search_calls
    assert (LEGACY_TOOLS_NAMESPACE_PREFIX, 100, 100) in store.search_calls
