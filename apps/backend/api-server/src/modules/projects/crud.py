from __future__ import annotations

from typing import Any

from fastcrud import FastCRUD

from src.modules.projects.models import (
    Project,
    WorkspaceApplyJournal,
    WorkspaceApplyJournalStep,
    WorkspaceBinding,
    WorkspaceChange,
    WorkspaceChangeSet,
    WorkspaceFolderIntent,
    WorkspaceRunLease,
    WorkspaceSnapshot,
    WorkspaceSnapshotEntry,
)

project_crud: Any = FastCRUD(Project)
workspace_binding_crud: Any = FastCRUD(WorkspaceBinding)
workspace_folder_intent_crud: Any = FastCRUD(WorkspaceFolderIntent)
workspace_snapshot_crud: Any = FastCRUD(WorkspaceSnapshot)
workspace_snapshot_entry_crud: Any = FastCRUD(WorkspaceSnapshotEntry)
workspace_run_lease_crud: Any = FastCRUD(WorkspaceRunLease)
workspace_changeset_crud: Any = FastCRUD(WorkspaceChangeSet)
workspace_change_crud: Any = FastCRUD(WorkspaceChange)
workspace_apply_journal_crud: Any = FastCRUD(WorkspaceApplyJournal)
workspace_apply_journal_step_crud: Any = FastCRUD(WorkspaceApplyJournalStep)
