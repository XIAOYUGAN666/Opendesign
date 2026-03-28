from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class PlannedStep:
    index: int
    name: str
    step_type: str
    input_summary: str


class CoordinatorPlanner:
    """将用户输入拆解为可执行步骤。"""

    def build_plan(self, user_input: str) -> list[PlannedStep]:
        cleaned = user_input.strip()
        if not cleaned:
            return [PlannedStep(index=1, name="empty_input", step_type="post_process", input_summary="空输入")]

        # MVP 规划策略：先分析任务，再生成结果。
        return [
            PlannedStep(index=1, name="analyze_intent", step_type="post_process", input_summary=cleaned[:120]),
            PlannedStep(index=2, name="model_generate", step_type="model_call", input_summary=cleaned[:120]),
        ]


PLANNER = CoordinatorPlanner()
