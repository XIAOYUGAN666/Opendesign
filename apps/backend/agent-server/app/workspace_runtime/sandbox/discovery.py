from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, Protocol
from uuid import UUID

from e2b import AsyncSandbox, SandboxQuery

_RUNTIME_OWNER = "workspace-sandbox"


class SandboxDiscoveryError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class AsyncSandboxPaginator(Protocol):
    @property
    def has_next(self) -> bool: ...

    def next_items(self) -> Awaitable[Sequence[Any]]: ...


SandboxList = Callable[[SandboxQuery], AsyncSandboxPaginator]


def creation_metadata(correlation_id: UUID) -> dict[str, str]:
    return {
        "runtime-owner": _RUNTIME_OWNER,
        "creation-id": str(correlation_id),
    }


class SandboxDiscovery:
    """Find only the one provider sandbox owned by one persisted correlation id."""

    def __init__(self, *, list_sandboxes: SandboxList | None = None) -> None:
        self._list_sandboxes = list_sandboxes or AsyncSandbox.list

    async def find_unique(self, correlation_id: UUID) -> str | None:
        expected_metadata = creation_metadata(correlation_id)
        try:
            paginator = self._list_sandboxes(SandboxQuery(metadata=expected_metadata))
            matches: list[str] = []
            while paginator.has_next:
                for item in await paginator.next_items():
                    matches.append(self._validate_item(item, expected_metadata))
        except SandboxDiscoveryError:
            raise
        except Exception as error:
            raise SandboxDiscoveryError("SANDBOX_DISCOVERY_UNAVAILABLE") from error

        if not matches:
            return None
        if len(matches) != 1:
            raise SandboxDiscoveryError("SANDBOX_DISCOVERY_AMBIGUOUS")
        return matches[0]

    @staticmethod
    def _validate_item(item: Any, expected_metadata: Mapping[str, str]) -> str:
        sandbox_id = getattr(item, "sandbox_id", None)
        metadata = getattr(item, "metadata", None)
        if (
            not isinstance(sandbox_id, str)
            or not sandbox_id
            or not isinstance(metadata, Mapping)
            or dict(metadata) != dict(expected_metadata)
        ):
            raise SandboxDiscoveryError("SANDBOX_DISCOVERY_CONTRACT_INVALID")
        return sandbox_id
