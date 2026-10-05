from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

import pytest
from e2b import SandboxQuery

from app.workspace_runtime.sandbox.discovery import SandboxDiscovery, SandboxDiscoveryError


@dataclass(frozen=True, slots=True)
class ListedSandbox:
    sandbox_id: str
    metadata: dict[str, str]


class Paginator:
    def __init__(self, pages: list[list[ListedSandbox]]) -> None:
        self._pages = pages

    @property
    def has_next(self) -> bool:
        return bool(self._pages)

    async def next_items(self) -> list[ListedSandbox]:
        return self._pages.pop(0)


@pytest.mark.asyncio
async def test_exact_correlation_discovery_exhausts_pages_and_returns_only_one_owned_sandbox() -> None:
    """Stopping at the first page could leave an ambiguous unknown create unresolved."""

    correlation = uuid4()
    queries: list[SandboxQuery] = []
    paginator = Paginator(
        [
            [],
            [
                ListedSandbox(
                    sandbox_id="provider-private-id",
                    metadata={
                        "runtime-owner": "workspace-sandbox",
                        "creation-id": str(correlation),
                    },
                )
            ],
        ]
    )

    def list_sandboxes(query: SandboxQuery) -> Paginator:
        queries.append(query)
        return paginator

    discovered = await SandboxDiscovery(list_sandboxes=list_sandboxes).find_unique(
        correlation
    )

    assert discovered == "provider-private-id"
    assert len(queries) == 1
    assert queries[0].metadata == {
        "runtime-owner": "workspace-sandbox",
        "creation-id": str(correlation),
    }


@pytest.mark.asyncio
async def test_discovery_rejects_mismatched_or_duplicate_remote_metadata() -> None:
    """Accepting a broad owner match could kill or connect an unrelated account resource."""

    correlation = uuid4()
    wrong_metadata = Paginator(
        [
            [
                ListedSandbox(
                    sandbox_id="provider-private-id",
                    metadata={
                        "runtime-owner": "workspace-sandbox",
                        "creation-id": str(uuid4()),
                    },
                )
            ]
        ]
    )
    with pytest.raises(SandboxDiscoveryError, match="SANDBOX_DISCOVERY_CONTRACT_INVALID"):
        await SandboxDiscovery(list_sandboxes=lambda _query: wrong_metadata).find_unique(
            correlation
        )

    exact_metadata = {
        "runtime-owner": "workspace-sandbox",
        "creation-id": str(correlation),
    }
    duplicates = Paginator(
        [
            [
                ListedSandbox(sandbox_id="provider-one", metadata=exact_metadata),
                ListedSandbox(sandbox_id="provider-two", metadata=exact_metadata),
            ]
        ]
    )
    with pytest.raises(SandboxDiscoveryError, match="SANDBOX_DISCOVERY_AMBIGUOUS"):
        await SandboxDiscovery(list_sandboxes=lambda _query: duplicates).find_unique(
            correlation
        )
