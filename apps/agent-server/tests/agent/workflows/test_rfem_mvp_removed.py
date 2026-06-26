from __future__ import annotations

import importlib.util


def test_rfem_mvp_workflow_module_is_removed() -> None:
    assert importlib.util.find_spec("app.agent.workflows.rfem_mvp") is None
