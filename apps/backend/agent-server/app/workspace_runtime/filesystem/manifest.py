from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal, Mapping

MAX_SNAPSHOT_FILES = 10_000
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 512 * 1024 * 1024
MAX_RELATIVE_PATH_BYTES = 1_024
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{number}" for number in range(1, 10)),
        *(f"LPT{number}" for number in range(1, 10)),
    }
)


class WorkspaceManifestError(RuntimeError):
    """The untrusted sandbox manifest or file content violates sync policy."""


@dataclass(frozen=True, slots=True)
class WorkspaceManifestEntry:
    relative_path: str
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class WorkspaceManifest:
    entries: tuple[WorkspaceManifestEntry, ...]

    @classmethod
    def from_entries(
        cls, entries: list[WorkspaceManifestEntry] | tuple[WorkspaceManifestEntry, ...]
    ) -> WorkspaceManifest:
        if len(entries) > MAX_SNAPSHOT_FILES:
            raise WorkspaceManifestError("workspace manifest exceeds file limit")
        seen_paths: set[str] = set()
        seen_casefolded_paths: set[str] = set()
        total_bytes = 0
        normalized: list[WorkspaceManifestEntry] = []
        for item in entries:
            _validate_relative_path(item.relative_path)
            _validate_entry(item)
            casefolded = item.relative_path.casefold()
            if item.relative_path in seen_paths or casefolded in seen_casefolded_paths:
                raise WorkspaceManifestError("workspace manifest has a path collision")
            seen_paths.add(item.relative_path)
            seen_casefolded_paths.add(casefolded)
            total_bytes += item.size_bytes
            if total_bytes > MAX_SNAPSHOT_BYTES:
                raise WorkspaceManifestError("workspace manifest exceeds byte limit")
            normalized.append(item)
        return cls(tuple(sorted(normalized, key=lambda item: item.relative_path)))

    @property
    def by_path(self) -> Mapping[str, WorkspaceManifestEntry]:
        return {item.relative_path: item for item in self.entries}


@dataclass(frozen=True, slots=True)
class WorkspaceManifestOperation:
    kind: Literal["add", "modify", "delete"]
    relative_path: str
    baseline_sha256: str | None
    result_sha256: str | None
    result_size_bytes: int | None


def parse_result_manifest(raw: bytes) -> WorkspaceManifest:
    if len(raw) > MAX_MANIFEST_BYTES:
        raise WorkspaceManifestError("workspace manifest is too large")
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError) as error:
        raise WorkspaceManifestError("workspace manifest is malformed") from error
    if not isinstance(payload, dict) or set(payload) != {"schemaVersion", "files"}:
        raise WorkspaceManifestError("workspace manifest schema is invalid")
    if payload["schemaVersion"] != 1 or not isinstance(payload["files"], list):
        raise WorkspaceManifestError("workspace manifest schema is invalid")
    entries: list[WorkspaceManifestEntry] = []
    for value in payload["files"]:
        if not isinstance(value, dict) or set(value) != {
            "relativePath",
            "sizeBytes",
            "sha256",
        }:
            raise WorkspaceManifestError("workspace manifest file is invalid")
        relative_path = value["relativePath"]
        size_bytes = value["sizeBytes"]
        sha256 = value["sha256"]
        if (
            not isinstance(relative_path, str)
            or type(size_bytes) is not int
            or not isinstance(sha256, str)
        ):
            raise WorkspaceManifestError("workspace manifest file is invalid")
        entries.append(
            WorkspaceManifestEntry(
                relative_path=relative_path,
                size_bytes=size_bytes,
                sha256=sha256,
            )
        )
    return WorkspaceManifest.from_entries(entries)


def compare_manifests(
    baseline: WorkspaceManifest,
    result: WorkspaceManifest,
) -> tuple[WorkspaceManifestOperation, ...]:
    baseline_by_path = baseline.by_path
    result_by_path = result.by_path
    operations: list[WorkspaceManifestOperation] = []
    for relative_path in sorted(set(baseline_by_path) | set(result_by_path)):
        before = baseline_by_path.get(relative_path)
        after = result_by_path.get(relative_path)
        if before is None:
            assert after is not None
            operations.append(
                WorkspaceManifestOperation(
                    kind="add",
                    relative_path=relative_path,
                    baseline_sha256=None,
                    result_sha256=after.sha256,
                    result_size_bytes=after.size_bytes,
                )
            )
        elif after is None:
            operations.append(
                WorkspaceManifestOperation(
                    kind="delete",
                    relative_path=relative_path,
                    baseline_sha256=before.sha256,
                    result_sha256=None,
                    result_size_bytes=None,
                )
            )
        elif before.sha256 != after.sha256 or before.size_bytes != after.size_bytes:
            operations.append(
                WorkspaceManifestOperation(
                    kind="modify",
                    relative_path=relative_path,
                    baseline_sha256=before.sha256,
                    result_sha256=after.sha256,
                    result_size_bytes=after.size_bytes,
                )
            )
    return tuple(operations)


def verify_content(entry: WorkspaceManifestEntry, content: bytes) -> None:
    if len(content) != entry.size_bytes:
        raise WorkspaceManifestError("workspace file length does not match manifest")
    if hashlib.sha256(content).hexdigest() != entry.sha256:
        raise WorkspaceManifestError("workspace file hash does not match manifest")


def _validate_entry(entry: WorkspaceManifestEntry) -> None:
    if entry.size_bytes < 0 or entry.size_bytes > MAX_FILE_BYTES:
        raise WorkspaceManifestError("workspace file exceeds size limit")
    if len(entry.sha256) != 64 or any(char not in "0123456789abcdef" for char in entry.sha256):
        raise WorkspaceManifestError("workspace file hash is invalid")


def _validate_relative_path(relative_path: str) -> None:
    if (
        not relative_path
        or "\x00" in relative_path
        or "\\" in relative_path
        or relative_path.startswith("/")
        or len(relative_path.encode("utf-8")) > MAX_RELATIVE_PATH_BYTES
    ):
        raise WorkspaceManifestError("workspace path is invalid")
    for part in relative_path.split("/"):
        if (
            not part
            or part in {".", ".."}
            or any(character in part for character in '<>:"|?*')
            or part.endswith((".", " "))
            or part.split(".", 1)[0].upper() in _WINDOWS_RESERVED_NAMES
        ):
            raise WorkspaceManifestError("workspace path is invalid")
