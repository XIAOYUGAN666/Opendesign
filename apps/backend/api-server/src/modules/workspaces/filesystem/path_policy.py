from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from src.modules.common.exceptions import WorkspaceSelectionInvalid
from src.modules.workspaces.filesystem.limits import MAX_RELATIVE_PATH_BYTES


class WorkspacePathInvalid(ValueError):
    """A workspace-relative path is unsafe for a cross-platform snapshot."""


_RESERVED_WINDOWS_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{number}" for number in range(1, 10)),
        *(f"LPT{number}" for number in range(1, 10)),
    }
)
_EXCLUDED_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".ssh",
        ".aws",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "build",
        "dist",
        ".cache",
        ".mypy_cache",
        ".pytest_cache",
    }
)
_EXCLUDED_FILE_NAMES = frozenset(
    {".env", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials"}
)
_REPARSE_POINT_ATTRIBUTE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


@dataclass(frozen=True, slots=True)
class CanonicalWorkspaceRoot:
    private_path: Path
    private_key: str
    display_name: str
    display_path: str


class WorkspacePathPolicy:
    def canonicalize_selected_directory(self, selected_path: str) -> CanonicalWorkspaceRoot:
        candidate = Path(selected_path)
        if not candidate.is_absolute():
            raise WorkspaceSelectionInvalid("relative_path")
        try:
            resolved = candidate.resolve(strict=True)
        except OSError as exc:
            raise WorkspaceSelectionInvalid("missing_path") from exc
        if not resolved.is_dir():
            raise WorkspaceSelectionInvalid("not_directory")
        return self._canonical_root(resolved)

    def allocate_managed_root(self, data_dir: Path, workspace_id: UUID) -> CanonicalWorkspaceRoot:
        workspace = data_dir / "workspaces" / str(workspace_id) / "workspace"
        return self._canonical_root(workspace)

    @staticmethod
    def validate_relative_path(relative_path: str) -> None:
        if (
            not relative_path
            or "\x00" in relative_path
            or "\\" in relative_path
            or relative_path.startswith("/")
            or len(relative_path.encode("utf-8")) > MAX_RELATIVE_PATH_BYTES
        ):
            raise WorkspacePathInvalid("workspace path is invalid")
        parts = relative_path.split("/")
        for part in parts:
            if (
                not part
                or part in {".", ".."}
                or any(character in part for character in '<>:"|?*')
                or part.endswith((".", " "))
            ):
                raise WorkspacePathInvalid("workspace path is invalid")
            device_name = part.split(".", 1)[0].upper()
            if device_name in _RESERVED_WINDOWS_NAMES:
                raise WorkspacePathInvalid("workspace path is invalid")

    @staticmethod
    def is_reparse_status(status: os.stat_result) -> bool:
        file_attributes = getattr(status, "st_file_attributes", 0)
        return bool(file_attributes & _REPARSE_POINT_ATTRIBUTE) or stat.S_ISLNK(status.st_mode)

    @staticmethod
    def is_excluded(relative_parts: tuple[str, ...], *, is_directory: bool) -> bool:
        leaf = relative_parts[-1].casefold()
        if is_directory:
            return leaf in _EXCLUDED_DIRECTORY_NAMES
        return (
            leaf in _EXCLUDED_FILE_NAMES
            or leaf.startswith(".env.")
            or leaf.endswith((".pem", ".key", ".pfx", ".p12"))
        )

    @staticmethod
    def _canonical_root(path: Path) -> CanonicalWorkspaceRoot:
        resolved = path.resolve(strict=False)
        private_path = str(resolved)
        private_key = private_path.casefold() if os.name == "nt" else private_path
        display_name = resolved.name
        return CanonicalWorkspaceRoot(
            private_path=resolved,
            private_key=private_key,
            display_name=display_name,
            display_path=f"…/{display_name}",
        )
