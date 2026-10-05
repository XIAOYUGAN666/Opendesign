from __future__ import annotations

from dataclasses import dataclass

SYNC_POLICY_VERSION = 1
MAX_SNAPSHOT_FILES = 10_000
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 512 * 1024 * 1024
MAX_RELATIVE_PATH_BYTES = 1_024


class WorkspaceLimitExceeded(ValueError):
    """A bounded workspace input exceeded the fixed sync policy."""


@dataclass(frozen=True, slots=True)
class WorkspaceLimits:
    max_files: int = MAX_SNAPSHOT_FILES
    max_file_bytes: int = MAX_FILE_BYTES
    max_snapshot_bytes: int = MAX_SNAPSHOT_BYTES
    max_relative_path_bytes: int = MAX_RELATIVE_PATH_BYTES

    def validate_file_count(self, count: int) -> None:
        if count < 0 or count > self.max_files:
            raise WorkspaceLimitExceeded("file count exceeds the workspace sync limit")

    def validate_file_size(self, size_bytes: int) -> None:
        if size_bytes < 0 or size_bytes > self.max_file_bytes:
            raise WorkspaceLimitExceeded("file size exceeds the workspace sync limit")

    def validate_snapshot_size(self, size_bytes: int) -> None:
        if size_bytes < 0 or size_bytes > self.max_snapshot_bytes:
            raise WorkspaceLimitExceeded("snapshot size exceeds the workspace sync limit")

    def validate_relative_path(self, relative_path: str) -> None:
        if len(relative_path.encode("utf-8")) > self.max_relative_path_bytes:
            raise WorkspaceLimitExceeded("relative path exceeds the workspace sync limit")
