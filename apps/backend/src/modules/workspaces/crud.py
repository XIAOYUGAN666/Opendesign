from __future__ import annotations

from typing import Any

from fastcrud import FastCRUD

from src.modules.workspaces.models import Workspace, WorkspaceBinding, WorkspaceFolderIntent

workspace_crud: Any = FastCRUD(Workspace)
workspace_binding_crud: Any = FastCRUD(WorkspaceBinding)
workspace_folder_intent_crud: Any = FastCRUD(WorkspaceFolderIntent)
