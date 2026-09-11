"""Initialize the Phase 4 application profile without deleting historical approval data.

The default dry run is intentionally read-only.  `--apply` writes only the new
application record as Ask at revision 1 when one is absent; it never imports a
legacy mode or tool-wide grant and never deletes historical checkpoints.
"""

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime

from langgraph_sdk import get_client

_LEGACY_NAMESPACE = ("approval", "settings")
_LEGACY_KEY = "defaults"
_NEW_NAMESPACE = ("application", "permission-profile")
_NEW_KEY = "current"


async def _run(*, apply: bool) -> int:
    url = os.environ.get("AGENT_SERVER_URL", "")
    token = os.environ.get("AGENT_SERVER_RUNTIME_TOKEN", "")
    if not url or not token:
        print("migration requires Agent Server runtime environment")
        return 2
    async with get_client(url=url, headers={"authorization": "Bearer " + token}) as client:
        old = await client.store.get_item(_LEGACY_NAMESPACE, _LEGACY_KEY)
        current = await client.store.get_item(_NEW_NAMESPACE, _NEW_KEY)
        report = {
            "legacyRecordPresent": old is not None,
            "applicationProfilePresent": current is not None,
            "wouldInitializeAsk": current is None,
            "applied": False,
        }
        if apply and current is None:
            await client.store.put_item(
                _NEW_NAMESPACE,
                _NEW_KEY,
                {
                    "profile": "ask_user",
                    "revision": 1,
                    "schemaVersion": 1,
                    "updatedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                },
                index=False,
            )
            report["applied"] = True
        print(report)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    arguments = parser.parse_args()
    return asyncio.run(_run(apply=arguments.apply))


if __name__ == "__main__":
    raise SystemExit(main())
