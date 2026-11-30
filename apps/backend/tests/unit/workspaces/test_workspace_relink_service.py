from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.workspaces.schemas import WorkspaceRelink


def test_workspace_relink_requires_exactly_one_workspace_intent_id() -> None:
    intent_id = uuid4()

    assert WorkspaceRelink(workspace_intent_id=intent_id).workspace_intent_id == intent_id

    with pytest.raises(ValidationError):
        WorkspaceRelink(workspace_intent_id=intent_id, unexpected=True)
