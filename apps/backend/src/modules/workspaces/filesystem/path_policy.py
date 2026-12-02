from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from src.modules.common.exceptions import WorkspaceSelectionInvalid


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
