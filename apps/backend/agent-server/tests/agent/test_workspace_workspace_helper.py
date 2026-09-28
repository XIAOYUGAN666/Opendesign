from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from app.workspace_runtime.filesystem.helper import MANIFEST_HELPER_SOURCE


def run_helper(tmp_path: Path, workspace: Path) -> subprocess.CompletedProcess[bytes]:
    helper = tmp_path / "workspace-manifest"
    helper.write_bytes(MANIFEST_HELPER_SOURCE)
    return subprocess.run(
        [sys.executable, str(helper), str(workspace)],
        capture_output=True,
        check=False,
    )


def test_manifest_helper_emits_sorted_binary_safe_bounded_entries(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    nested = workspace / "nested"
    nested.mkdir(parents=True)
    first = b"\x00\xffOpenDesign\n"
    second = b"42\n"
    (workspace / "z.bin").write_bytes(first)
    (nested / "a.txt").write_bytes(second)

    completed = run_helper(tmp_path, workspace)

    assert completed.returncode == 0
    assert completed.stderr == b""
    assert json.loads(completed.stdout) == {
        "schemaVersion": 1,
        "files": [
            {
                "relativePath": "nested/a.txt",
                "sizeBytes": len(second),
                "sha256": hashlib.sha256(second).hexdigest(),
            },
            {
                "relativePath": "z.bin",
                "sizeBytes": len(first),
                "sha256": hashlib.sha256(first).hexdigest(),
            },
        ],
    }


def test_manifest_helper_rejects_hardlinks_outside_the_workspace(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"outside")
    os.link(outside, workspace / "linked.bin")

    completed = run_helper(tmp_path, workspace)

    assert completed.returncode != 0
    assert completed.stdout == b""
    assert completed.stderr.splitlines() == [b"workspace manifest failed"]
