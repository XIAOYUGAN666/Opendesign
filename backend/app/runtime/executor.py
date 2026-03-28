from __future__ import annotations

from dataclasses import dataclass

from app.runtime.model_router import MODEL_ROUTER
from app.runtime.planner import PlannedStep


@dataclass(slots=True)
class StepResult:
    step_index: int
    step_name: str
    status: str
    output: str


class WorkerExecutor:
    """按计划执行步骤，返回逐步结果。"""

    async def execute_step(self, *, step: PlannedStep, user_input: str, model: str) -> StepResult:
        if step.step_type == "model_call":
            output = await MODEL_ROUTER.generate(model=model, user_input=user_input)
            return StepResult(step_index=step.index, step_name=step.name, status="completed", output=output)

        return StepResult(
            step_index=step.index,
            step_name=step.name,
            status="completed",
            output=f"步骤 {step.name} 已完成",
        )


EXECUTOR = WorkerExecutor()
