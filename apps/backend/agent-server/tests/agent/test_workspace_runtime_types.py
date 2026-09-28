from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.workspace_runtime.types import (
    WorkspaceRuntimeBinding,
    WorkspaceRuntimeThread,
    WorkspaceRuntimeThreadMetadata,
)


def test_runtime_contract_types_are_frozen_and_reject_unknown_wire_fields() -> None:
    workspace_id = uuid4()
    metadata = WorkspaceRuntimeThreadMetadata.model_validate(
        {
            "graph_id": "agent",
            "workspace_id": str(workspace_id),
            "workspace_binding_version": 3,
        }
    )
    binding = WorkspaceRuntimeBinding.model_validate(
        {
            "workspaceId": str(workspace_id),
            "workspaceBindingVersion": 3,
            "workspaceStatus": "active",
            "bindingAvailability": "available",
            "syncPolicyVersion": 1,
        }
    )
    thread = WorkspaceRuntimeThread(thread_id=uuid4(), metadata=metadata)

    assert thread.metadata == metadata
    assert binding.workspace_id == workspace_id
    with pytest.raises(ValidationError):
        WorkspaceRuntimeBinding.model_validate(
            {
                "workspaceId": str(workspace_id),
                "workspaceBindingVersion": 3,
                "workspaceStatus": "active",
                "bindingAvailability": "available",
                "syncPolicyVersion": 1,
                "privatePath": "C:/must-not-cross-boundary",
            }
        )
    with pytest.raises(ValidationError):
        metadata.workspace_binding_version = 4
