from __future__ import annotations

from collections.abc import Iterable

import pytest

import app.agent.harness as harness
from app.agent.harness.middleware import BaseAgentMiddleware, MiddlewareSpec
from app.agent.harness.planner import MiddlewarePlanError, plan_middlewares


class _Middleware(BaseAgentMiddleware):
    def __init__(
        self,
        name: str,
        *,
        provides: Iterable[str] = (),
        requires: Iterable[str] = (),
        optional_requires: Iterable[str] = (),
        before: Iterable[str] = (),
        after: Iterable[str] = (),
        phases: Iterable[str] = (),
    ) -> None:
        self.name = name
        self.spec: MiddlewareSpec = {
            "name": name,
            "provides": set(provides),
            "requires": set(requires),
            "optional_requires": set(optional_requires),
            "before": set(before),
            "after": set(after),
            "phases": set(phases),
        }


def _names(middlewares: list[BaseAgentMiddleware]) -> list[str]:
    return [middleware.name for middleware in middlewares]


def test_capability_requires_sort_after_provider():
    state = _Middleware("state", provides={"state.projected"})
    prompt = _Middleware("prompt", requires={"state.projected"})

    planned = plan_middlewares([prompt, state])

    assert _names(planned) == ["state", "prompt"]


def test_before_and_after_constraints_sort_around_target():
    trace = _Middleware("trace", before={"approval"})
    approval = _Middleware("approval")
    audit = _Middleware("audit", after={"approval"})

    planned = plan_middlewares([audit, approval, trace])

    assert _names(planned) == ["trace", "approval", "audit"]


def test_missing_required_capability_raises_plan_error():
    prompt = _Middleware("prompt", requires={"state.projected"})

    with pytest.raises(MiddlewarePlanError, match="missing capability") as exc_info:
        plan_middlewares([prompt])

    assert "state.projected" in str(exc_info.value)


def test_cycle_raises_plan_error():
    first = _Middleware("first", before={"second"})
    second = _Middleware("second", before={"first"})

    with pytest.raises(MiddlewarePlanError, match="cycle"):
        plan_middlewares([first, second])


def test_duplicate_middleware_names_raise_plan_error():
    first = _Middleware("trace")
    second = _Middleware("trace")

    with pytest.raises(MiddlewarePlanError, match="duplicate"):
        plan_middlewares([first, second])


def test_optional_requires_sorts_only_when_provider_exists():
    state = _Middleware("state", provides={"state.projected"})
    prompt = _Middleware("prompt", optional_requires={"state.projected"})
    formatter = _Middleware("formatter", optional_requires={"state.formatted"})

    planned = plan_middlewares([prompt, state, formatter])

    assert _names(planned) == ["state", "prompt", "formatter"]


def test_unknown_before_after_targets_are_ignored():
    trace = _Middleware("trace", before={"approval"})
    audit = _Middleware("audit", after={"approval"})

    planned = plan_middlewares([audit, trace])

    assert _names(planned) == ["audit", "trace"]


def test_independent_middlewares_keep_stable_order():
    middlewares = [
        _Middleware("prompt"),
        _Middleware("state"),
        _Middleware("trace"),
    ]

    planned = plan_middlewares(middlewares)

    assert _names(planned) == ["prompt", "state", "trace"]


def test_duplicate_provided_capability_raises_plan_error():
    first = _Middleware("first-state", provides={"state.projected"})
    second = _Middleware("second-state", provides={"state.projected"})

    with pytest.raises(MiddlewarePlanError, match="duplicate"):
        plan_middlewares([first, second])


def test_harness_package_exports_planner_api():
    assert harness.BaseAgentMiddleware is BaseAgentMiddleware
    assert harness.MiddlewarePlanError is MiddlewarePlanError
    assert harness.MiddlewareSpec is MiddlewareSpec
    assert harness.plan_middlewares is plan_middlewares
