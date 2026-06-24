from __future__ import annotations

from pathlib import Path

import yaml

from app.agent.workflows.models import WorkflowRegistry

DEFAULTS_PATH = Path(__file__).with_name("defaults.yaml")


def load_default_workflow_registry() -> WorkflowRegistry:
    return load_workflow_registry(DEFAULTS_PATH)


def load_workflow_registry(path: str | Path) -> WorkflowRegistry:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return WorkflowRegistry.model_validate(raw)
