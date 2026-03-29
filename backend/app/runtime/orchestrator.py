from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import AsyncIterator

from app.runtime.event_mapper import (
    build_cancel_ack_event,
    build_error_event,
    build_progress_event,
    build_result_event,
)
from app.runtime.config import SETTINGS
from app.runtime.error_policy import classify_runtime_error
from app.runtime.executor import EXECUTOR
from app.runtime.planner import PLANNER
from app.runtime.queue_scheduler import QUEUE_SCHEDULER
from app.state.task_repository import TASK_REPOSITORY
from app.telemetry.metrics import METRICS


@dataclass(slots=True)
class AgentExecutionRequest:
    task_id: str
    tenant_id: str
    client_id: str
    user_id: str
    session_id: str
    input_prompt: str
    model: str
    trace_id: str
    run_id: str
    is_retry: bool = False


class AgentOrchestrator:
    async def stream(self, request: AgentExecutionRequest) -> AsyncIterator[dict]:
        if SETTINGS.model_auto_fallback:
            raise RuntimeError("MODEL_AUTO_FALLBACK 必须为 false，US2 策略禁止自动回退")

        plan = PLANNER.build_plan(request.input_prompt)
        final_output = "任务已完成"
        seq = 0

        async with QUEUE_SCHEDULER.session_slot(session_id=request.session_id, task_id=request.task_id):
            for step in plan:
                if QUEUE_SCHEDULER.is_cancelled(request.task_id):
                    await TASK_REPOSITORY.update_task_status(
                        task_id=request.task_id,
                        status="cancelled",
                        current_step_index=step.index,
                        error={"code": "TASK_CANCELLED", "message": "任务已取消"},
                    )
                    seq += 1
                    yield build_cancel_ack_event(
                        task_id=request.task_id,
                        seq=seq,
                        message="任务已取消",
                        trace_id=request.trace_id,
                        run_id=request.run_id,
                        tenant_id=request.tenant_id,
                        client_id=request.client_id,
                        session_id=request.session_id,
                        user_id=request.user_id,
                    )
                    return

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
                seq += 1
                progress_event = build_progress_event(
                    task_id=request.task_id,
                    seq=seq,
                    step_index=step.index,
                    message=f"正在执行步骤: {step.name}",
                    trace_id=request.trace_id,
                    run_id=request.run_id,
                    tenant_id=request.tenant_id,
                    client_id=request.client_id,
                    session_id=request.session_id,
                    user_id=request.user_id,
                )
                progress_event["tool_state"] = {
                    "status": "running",
                    "tool_name": step.name,
                    "input_summary": step.input_summary,
                    "step_type": step.step_type,
                }
                yield progress_event

                try:
                    result = await EXECUTOR.execute_step(
                        step=step,
                        user_input=request.input_prompt,
                        model=request.model,
                    )
                    final_output = result.output
                except Exception as exc:
                    decision = classify_runtime_error(exc)
                    await TASK_REPOSITORY.update_task_status(
                        task_id=request.task_id,
                        status="failed",
                        current_step_index=step.index,
                        error={
                            "code": decision.code,
                            "message": decision.message,
                            "retry_hint": decision.retry_hint,
                            "retryable": decision.retryable,
                        },
                    )
                    METRICS.incr("agent_error_total")
                    if decision.code == "PROVIDER_TIMEOUT":
                        METRICS.incr("provider_timeout_total")
                    seq += 1
                    error_event = build_error_event(
                        task_id=request.task_id,
                        seq=seq,
                        code=decision.code,
                        message=decision.message,
                        trace_id=request.trace_id,
                        run_id=request.run_id,
                        tenant_id=request.tenant_id,
                        client_id=request.client_id,
                        session_id=request.session_id,
                        user_id=request.user_id,
                    )
                    error_event["retry_hint"] = decision.retry_hint
                    error_event["retryable"] = decision.retryable
                    yield error_event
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

            seq += 1
            yield build_result_event(
                task_id=request.task_id,
                seq=seq,
                status="completed",
                output=final_output,
                trace_id=request.trace_id,
                run_id=request.run_id,
                tenant_id=request.tenant_id,
                client_id=request.client_id,
                session_id=request.session_id,
                user_id=request.user_id,
            )


ORCHESTRATOR = AgentOrchestrator()
