"""Copy retired approval Store records into the active namespaces once.

The script is deliberately separate from the runtime. It never reads legacy
namespaces for normal request handling, does not delete source records, and
requires ``--apply`` before it writes anything.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


LEGACY_SETTINGS_NAMESPACE = ("opendesign", "approval", "settings")
LEGACY_TOOLS_NAMESPACE_PREFIX = ("opendesign", "approval", "tools")
TARGET_SETTINGS_NAMESPACE = ("approval", "settings")
TARGET_TOOLS_NAMESPACE_PREFIX = ("approval", "tools")
SETTINGS_KEY = "defaults"
PAGE_SIZE = 100


class StoreClient(Protocol):
    def search_items(
        self,
        namespace_prefix: Sequence[str],
        /,
        *,
        limit: int,
        offset: int,
    ) -> Mapping[str, Any]: ...

    def put_item(
        self,
        namespace: Sequence[str],
        /,
        key: str,
        value: Mapping[str, Any],
        *,
        index: bool,
    ) -> None: ...


@dataclass(frozen=True)
class StoreItem:
    namespace: tuple[str, ...]
    key: str
    value: dict[str, Any]


@dataclass(frozen=True)
class MigrationEntry:
    source: StoreItem
    target_namespace: tuple[str, ...]


@dataclass(frozen=True)
class MigrationPlan:
    entries: tuple[MigrationEntry, ...]
    skipped: int

    @property
    def to_copy(self) -> int:
        return len(self.entries)


class MigrationConflictError(RuntimeError):
    """A target record exists with a different approval preference."""


class MigrationValidationError(ValueError):
    """A legacy Store record cannot be safely mapped to the active layout."""


def _item_from_payload(payload: object) -> StoreItem:
    if not isinstance(payload, Mapping):
        raise MigrationValidationError("Store search returned a non-object item")
    raw_namespace = payload.get("namespace")
    raw_key = payload.get("key")
    raw_value = payload.get("value")
    if (
        not isinstance(raw_namespace, list)
        or not all(isinstance(part, str) for part in raw_namespace)
        or not isinstance(raw_key, str)
        or not raw_key
        or not isinstance(raw_value, Mapping)
    ):
        raise MigrationValidationError("Store search returned an invalid approval item")
    return StoreItem(tuple(raw_namespace), raw_key, dict(raw_value))


def _search_all(store: StoreClient, namespace_prefix: tuple[str, ...]) -> list[StoreItem]:
    offset = 0
    found: list[StoreItem] = []
    while True:
        response = store.search_items(namespace_prefix, limit=PAGE_SIZE, offset=offset)
        raw_items = response.get("items") if isinstance(response, Mapping) else None
        if not isinstance(raw_items, list):
            raise MigrationValidationError("Store search returned no items list")
        page = [_item_from_payload(item) for item in raw_items]
        found.extend(page)
        if len(page) < PAGE_SIZE:
            return found
        offset += len(page)


def _legacy_entries(store: StoreClient) -> list[MigrationEntry]:
    entries: list[MigrationEntry] = []
    for item in _search_all(store, LEGACY_SETTINGS_NAMESPACE):
        if item.namespace != LEGACY_SETTINGS_NAMESPACE:
            continue
        entries.append(MigrationEntry(item, TARGET_SETTINGS_NAMESPACE))

    for item in _search_all(store, LEGACY_TOOLS_NAMESPACE_PREFIX):
        if item.namespace[: len(LEGACY_TOOLS_NAMESPACE_PREFIX)] != LEGACY_TOOLS_NAMESPACE_PREFIX:
            continue
        connector = item.namespace[len(LEGACY_TOOLS_NAMESPACE_PREFIX) :]
        if len(connector) != 1 or not connector[0]:
            raise MigrationValidationError(
                "Legacy approval tool policy has an invalid connector namespace"
            )
        entries.append(
            MigrationEntry(item, (*TARGET_TOOLS_NAMESPACE_PREFIX, connector[0]))
        )
    return sorted(entries, key=lambda entry: (entry.target_namespace, entry.source.key))


def _target_items(
    store: StoreClient, entries: Sequence[MigrationEntry]
) -> dict[tuple[tuple[str, ...], str], StoreItem]:
    targets: dict[tuple[tuple[str, ...], str], StoreItem] = {}
    namespaces = sorted({entry.target_namespace for entry in entries})
    for namespace in namespaces:
        for item in _search_all(store, namespace):
            if item.namespace == namespace:
                targets[(namespace, item.key)] = item
    return targets


def plan_migration(store: StoreClient) -> MigrationPlan:
    source_entries = _legacy_entries(store)
    target_items = _target_items(store, source_entries)
    entries: list[MigrationEntry] = []
    skipped = 0
    conflicts: list[str] = []
    for entry in source_entries:
        target = target_items.get((entry.target_namespace, entry.source.key))
        if target is None:
            entries.append(entry)
        elif target.value == entry.source.value:
            skipped += 1
        else:
            conflicts.append(
                f"{'/'.join(entry.target_namespace)}:{entry.source.key}"
            )
    if conflicts:
        raise MigrationConflictError(
            "Approval migration found conflicting target records: "
            + ", ".join(conflicts)
        )
    return MigrationPlan(tuple(entries), skipped)


def apply_plan(store: StoreClient, plan: MigrationPlan) -> None:
    for entry in plan.entries:
        store.put_item(
            entry.target_namespace,
            entry.source.key,
            entry.source.value,
            index=False,
        )


def migrate(store: StoreClient, *, apply: bool) -> MigrationPlan:
    """Create a fully preflighted plan and optionally copy its records."""
    plan = plan_migration(store)
    if apply:
        apply_plan(store, plan)
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Copy legacy approval Store records into active namespaces."
    )
    parser.add_argument("--url", default="http://127.0.0.1:2024")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write a preflighted plan. Omit this flag for a dry run.",
    )
    args = parser.parse_args()

    from langgraph_sdk import get_sync_client

    with get_sync_client(url=args.url, api_key=None) as client:
        plan = migrate(client.store, apply=args.apply)
        print(f"Approval migration: copy={plan.to_copy}, skipped={plan.skipped}")
        if not args.apply:
            print("Dry run only. Re-run with --apply to copy the listed records.")
            return
        verified = plan_migration(client.store)
        if verified.to_copy != 0:
            raise RuntimeError("Approval migration verification found pending copies")
        print(f"Verified active namespaces; skipped={verified.skipped}")


if __name__ == "__main__":
    main()
