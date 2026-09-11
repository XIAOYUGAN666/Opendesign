from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.project_runtime.types import (
    ProjectRuntimeBinding,
    ProjectRuntimeThread,
    ProjectRuntimeThreadMetadata,
)


def test_runtime_contract_types_are_frozen_and_reject_unknown_wire_fields() -> None:
    project_id = uuid4()
    metadata = ProjectRuntimeThreadMetadata.model_validate(
        {
            "graph_id": "agent",
            "project_id": str(project_id),
            "workspace_binding_version": 3,
        }
    )
    binding = ProjectRuntimeBinding.model_validate(
        {
            "projectId": str(project_id),
            "workspaceBindingVersion": 3,
            "projectStatus": "active",
            "bindingAvailability": "available",
            "syncPolicyVersion": 1,
        }
    )
    thread = ProjectRuntimeThread(thread_id=uuid4(), metadata=metadata)

    assert thread.metadata == metadata
    assert binding.project_id == project_id
    with pytest.raises(ValidationError):
        ProjectRuntimeBinding.model_validate(
            {
                "projectId": str(project_id),
                "workspaceBindingVersion": 3,
                "projectStatus": "active",
                "bindingAvailability": "available",
                "syncPolicyVersion": 1,
                "privatePath": "C:/must-not-cross-boundary",
            }
        )
    with pytest.raises(ValidationError):
        metadata.workspace_binding_version = 4
