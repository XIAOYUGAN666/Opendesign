from __future__ import annotations

from typing import Any

from fastcrud import FastCRUD

from src.modules.projects.models import Project, WorkspaceBinding, WorkspaceFolderIntent

project_crud: Any = FastCRUD(Project)
workspace_binding_crud: Any = FastCRUD(WorkspaceBinding)
workspace_folder_intent_crud: Any = FastCRUD(WorkspaceFolderIntent)
