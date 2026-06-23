from __future__ import annotations

from pathlib import Path

import yaml

from app.agent.policy.models import HarnessPolicy, HarnessPolicySet, TaskClass

DEFAULTS_PATH = Path(__file__).with_name("defaults.yaml")


def load_harness_policy(path: Path) -> HarnessPolicySet:
    return HarnessPolicySet.model_validate(
        yaml.safe_load(path.read_text(encoding="utf-8"))
    )


def load_builtin_harness_policy() -> HarnessPolicySet:
    return load_harness_policy(DEFAULTS_PATH)


def resolve_policy(task_class: TaskClass, policy_set: HarnessPolicySet) -> HarnessPolicy:
    return policy_set.policies.get(task_class) or policy_set.policies["unknown"]
