from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.projects.schemas import ProjectRelink


def test_project_relink_requires_exactly_one_workspace_intent_id() -> None:
    intent_id = uuid4()

    assert ProjectRelink(workspace_intent_id=intent_id).workspace_intent_id == intent_id

    with pytest.raises(ValidationError):
        ProjectRelink(workspace_intent_id=intent_id, unexpected=True)
