from __future__ import annotations

MANIFEST_HELPER_ROOT = "/opt/opendesign"
MANIFEST_HELPER_PATH = f"{MANIFEST_HELPER_ROOT}/workspace-manifest"
MANIFEST_HELPER_MODE_COMMAND = f"chmod 0555 {MANIFEST_HELPER_PATH}"

MANIFEST_HELPER_SOURCE = b"""#!/usr/bin/env python3
import hashlib
import json
import os
import stat
import sys

MAX_FILES = 10_000
MAX_VISITED_ENTRIES = 20_000
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
MAX_RELATIVE_PATH_BYTES = 1_024
MAX_MANIFEST_BYTES = 4 * 1024 * 1024


def fail():
    sys.stderr.write("workspace manifest failed\\n")
    raise SystemExit(1)


def stable_identity(value):
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
    )


def build_manifest(root_argument):
    root = os.path.abspath(root_argument)
    root_info = os.lstat(root)
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        fail()

    files = []
    total_bytes = 0
    visited_entries = 0
    for current, directories, names in os.walk(root, topdown=True, followlinks=False):
        directories.sort()
        names.sort()
        current_info = os.lstat(current)
        if stat.S_ISLNK(current_info.st_mode) or not stat.S_ISDIR(current_info.st_mode):
            fail()
        for directory in directories:
            visited_entries += 1
            directory_info = os.lstat(os.path.join(current, directory))
            if stat.S_ISLNK(directory_info.st_mode) or not stat.S_ISDIR(
                directory_info.st_mode
            ):
                fail()
        for name in names:
            visited_entries += 1
            if visited_entries > MAX_VISITED_ENTRIES or len(files) >= MAX_FILES:
                fail()
            path = os.path.join(current, name)
            before = os.lstat(path)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                fail()
            relative_path = os.path.relpath(path, root).replace(os.sep, "/")
            if (
                not relative_path
                or relative_path.startswith("../")
                or len(relative_path.encode("utf-8")) > MAX_RELATIVE_PATH_BYTES
                or before.st_size > MAX_FILE_BYTES
            ):
                fail()
            total_bytes += before.st_size
            if total_bytes > MAX_TOTAL_BYTES:
                fail()

            digest = hashlib.sha256()
            bytes_read = 0
            with open(path, "rb", buffering=0) as stream:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    bytes_read += len(chunk)
                    if bytes_read > MAX_FILE_BYTES:
                        fail()
                    digest.update(chunk)
            after = os.lstat(path)
            if (
                bytes_read != before.st_size
                or stable_identity(before) != stable_identity(after)
            ):
                fail()
            files.append(
                {
                    "relativePath": relative_path,
                    "sizeBytes": bytes_read,
                    "sha256": digest.hexdigest(),
                }
            )

    files.sort(key=lambda item: item["relativePath"])
    payload = json.dumps(
        {"schemaVersion": 1, "files": files},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(payload) > MAX_MANIFEST_BYTES:
        fail()
    return payload


def main():
    if len(sys.argv) != 2:
        fail()
    try:
        payload = build_manifest(sys.argv[1])
    except SystemExit:
        raise
    except Exception:
        fail()
    sys.stdout.buffer.write(payload)


if __name__ == "__main__":
    main()
"""
