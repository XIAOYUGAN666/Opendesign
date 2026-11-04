from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "user, allowed", [("root", True), (None, False), ("user", False)]
)
def test_fixture_helper_exists_preserves_sdk_user_boundary(
    user: str | None, allowed: bool
) -> None:
    # The fixture installs process-local provider seams on import. A child keeps
    # those seams out of the production-composition tests in this pytest process.
    code = """
import asyncio
import json
import sys
from tests.fixtures.workspace_execution_agent import _Files
from app.workspace_runtime.filesystem.helper import MANIFEST_HELPER_PATH
async def check():
    try:
        exists = await _Files().exists(MANIFEST_HELPER_PATH, user=json.loads(sys.argv[1]))
    except PermissionError:
        return {"allowed": False}
    return {"allowed": True, "exists": exists}
print(json.dumps(asyncio.run(check())))
"""
    result = subprocess.run(
        [sys.executable, "-c", code, json.dumps(user)],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    value = json.loads(result.stdout.strip().splitlines()[-1])
    assert value["allowed"] is allowed
    if allowed:
        assert value["exists"] is False
