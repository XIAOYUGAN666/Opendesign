from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import AsyncIterator

from app.runtime.executor import EXECUTOR
from app.runtime.planner import PLANNER
from app.state.task_repository import TASK_REPOSITORY
from app.telemetry.metrics import METRICS


@dataclass(slots=True)
class AgentExecutionRequest:
    task_id: str
    tenant_id: str
    client_id: str
    input_prompt: str
    model: str
    trace_id: str
    run_id: str
    is_retry: bool = False


class AgentOrchestrator:
    async def stream(self, request: AgentExecutionRequest) -> AsyncIterator[dict]:
        plan = PLANNER.build_plan(request.input_prompt)
        final_output = "任务已完成"

        for step in plan:
            await TASK_REPOSITORY.upsert_step(
                step_id=str(uuid.uuid4()),
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                idx=step.index,
                name=step.name,
                status="running",
                payload={"step_type": step.step_type, "input_summary": step.input_summary},
            )
            await TASK_REPOSITORY.update_task_status(
                task_id=request.task_id,
                status="running",
                current_step_index=step.index,
            )
            event = {
                "type": "progress",
                "task_id": request.task_id,
                "seq": step.index,
                "step_index": step.index,
                "status": "running",
                "message": f"正在执行步骤: {step.name}",
                "trace_id": request.trace_id,
                "run_id": request.run_id,
                "tenant_id": request.tenant_id,
                "client_id": request.client_id,
            }
            yield event

            try:
                result = await EXECUTOR.execute_step(
                    step=step,
                    user_input=request.input_prompt,
                    model=request.model,
                )
                final_output = result.output
            except Exception as exc:
                await TASK_REPOSITORY.update_task_status(
                    task_id=request.task_id,
                    status="failed",
                    current_step_index=step.index,
                    error={"code": "INTERNAL_ERROR", "message": str(exc)},
                )
                METRICS.incr("agent_error_total")
                yield {
                    "type": "error",
                    "task_id": request.task_id,
                    "seq": step.index,
                    "code": "INTERNAL_ERROR",
                    "message": str(exc),
                    "trace_id": request.trace_id,
                    "run_id": request.run_id,
                    "tenant_id": request.tenant_id,
                    "client_id": request.client_id,
                }
                return

            await TASK_REPOSITORY.upsert_step(
                step_id=str(uuid.uuid4()),
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                idx=step.index,
                name=step.name,
                status="completed",
                payload={"output": result.output},
            )

        await TASK_REPOSITORY.update_task_status(
            task_id=request.task_id,
            status="completed",
            current_step_index=len(plan),
        )
        METRICS.incr("agent_success_total")

        yield {
            "type": "result",
            "task_id": request.task_id,
            "seq": len(plan) + 1,
            "status": "completed",
            "output": final_output,
            "trace_id": request.trace_id,
            "run_id": request.run_id,
            "tenant_id": request.tenant_id,
            "client_id": request.client_id,
        }


ORCHESTRATOR = AgentOrchestrator()
