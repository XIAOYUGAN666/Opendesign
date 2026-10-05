from __future__ import annotations

import hashlib
import json

import pytest

from app.workspace_runtime.filesystem.manifest import (
    MAX_FILE_BYTES,
    WorkspaceManifest,
    WorkspaceManifestEntry,
    WorkspaceManifestError,
    compare_manifests,
    parse_result_manifest,
    verify_content,
)


def entry(path: str, content: bytes) -> WorkspaceManifestEntry:
    return WorkspaceManifestEntry(
        relative_path=path,
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
    )


def test_manifest_is_posix_sorted_and_computes_add_modify_delete_for_binary_and_empty_files() -> None:
    baseline = WorkspaceManifest.from_entries(
        [entry("src/keep.bin", b"\x00\xff"), entry("old.txt", b"old")]
    )
    result = WorkspaceManifest.from_entries(
        [
            entry("empty.txt", b""),
            entry("src/keep.bin", b"changed"),
            entry("new.bin", b"\x00\xff\x01"),
        ]
    )

    operations = compare_manifests(baseline, result)

    assert [(operation.kind, operation.relative_path) for operation in operations] == [
        ("add", "empty.txt"),
        ("add", "new.bin"),
        ("delete", "old.txt"),
        ("modify", "src/keep.bin"),
    ]
    assert operations[0].result_size_bytes == 0
    verify_content(result.by_path["new.bin"], b"\x00\xff\x01")


@pytest.mark.parametrize(
    "relative_path",
    [
        "/absolute.txt",
        "dir\\windows.txt",
        "dir/../escape.txt",
        "CON",
        "trailing.",
        "a/<illegal>.txt",
        "\x00",
        "x" * 1025,
    ],
)
def test_manifest_rejects_unsafe_or_windows_illegal_paths(relative_path: str) -> None:
    with pytest.raises(WorkspaceManifestError):
        WorkspaceManifest.from_entries([entry(relative_path, b"x")])


def test_manifest_rejects_casefold_collisions_nonregular_payloads_and_frozen_limits() -> None:
    with pytest.raises(WorkspaceManifestError):
        WorkspaceManifest.from_entries([entry("Readme.md", b"a"), entry("README.md", b"b")])
    with pytest.raises(WorkspaceManifestError):
        WorkspaceManifest.from_entries(
            [
                WorkspaceManifestEntry(
                    relative_path="large.bin",
                    size_bytes=MAX_FILE_BYTES + 1,
                    sha256="a" * 64,
                )
            ]
        )
    payload = json.dumps(
        {
            "schemaVersion": 1,
            "files": [
                {
                    "relativePath": "symlink",
                    "sizeBytes": 0,
                    "sha256": hashlib.sha256(b"").hexdigest(),
                    "type": "symlink",
                }
            ],
        }
    ).encode()
    with pytest.raises(WorkspaceManifestError):
        parse_result_manifest(payload)


def test_result_manifest_and_downloaded_bytes_are_revalidated() -> None:
    content = b"content"
    payload = json.dumps(
        {
            "schemaVersion": 1,
            "files": [
                {
                    "relativePath": "a.txt",
                    "sizeBytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            ],
        }
    ).encode()

    manifest = parse_result_manifest(payload)

    assert manifest.entries == (entry("a.txt", content),)
    with pytest.raises(WorkspaceManifestError):
        verify_content(manifest.entries[0], b"other")
