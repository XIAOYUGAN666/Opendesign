from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.workspace_runtime.workspace_draft import DraftReference


def test_draft_reference_is_strict_and_keeps_the_overlay_identity() -> None:
    value = DraftReference(
        task_id=uuid4(),
        overlay_version=2,
        logical_run_id=uuid4(),
        interrupt_id="approval-1",
    )

    stored = value.storage_value()
    assert stored["schemaVersion"] == 1
    assert stored["taskId"] == str(value.task_id)
    assert stored["overlayVersion"] == 2
    assert "sandboxId" not in str(stored)
    assert DraftReference.from_storage(stored) == value
    with pytest.raises(ValidationError):
        DraftReference.model_validate({**stored, "sandboxId": "private"})
    with pytest.raises(ValidationError):
        DraftReference.model_validate({**stored, "interruptId": "../other"})
