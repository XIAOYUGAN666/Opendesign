from __future__ import annotations

import argparse
import asyncio
import os
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx
from langgraph_sdk import get_client


PAGE_SIZE = 50


def _credentials() -> tuple[str, str]:
    url = os.environ.get("AGENT_SERVER_URL", "").strip()
    token = os.environ.get("AGENT_SERVER_MIGRATION_TOKEN", "")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or not token:
        raise RuntimeError("migration credentials are unavailable")
    return url.rstrip("/"), token


async def _dry_run() -> dict[str, int | str]:
    url, token = _credentials()
    scanned = 0
    orphaned = 0
    async with get_client(
        url=url,
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        offset = 0
        while True:
            page = await client.threads.search(
                metadata={"graph_id": "agent"},
                limit=PAGE_SIZE,
                offset=offset,
                sort_by="created_at",
                sort_order="asc",
            )
            if not page:
                break
            scanned += len(page)
            orphaned += sum(
                1
                for thread in page
                if isinstance(thread, Mapping)
                and isinstance(thread.get("metadata"), Mapping)
                and "project_id" not in thread["metadata"]
            )
            offset += len(page)
            if len(page) < PAGE_SIZE:
                break
    return {"mode": "dry-run", "scannedCount": scanned, "orphanCount": orphaned}


async def _apply() -> dict[str, Any]:
    url, token = _credentials()
    async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
        response = await client.post(
            f"{url}/application/migrations/thread-project-bindings",
            headers={"Authorization": f"Bearer {token}"},
        )
    if response.status_code != 200:
        raise RuntimeError("migration trigger failed")
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("migration returned an invalid status")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate legacy Agent Threads safely.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="trigger the migration; without this flag only counts are reported",
    )
    args = parser.parse_args()
    try:
        result = asyncio.run(_apply() if args.apply else _dry_run())
    except Exception:
        print('{"status":"failed","error":"MIGRATION_UNAVAILABLE"}')
        return 1
    import json

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

