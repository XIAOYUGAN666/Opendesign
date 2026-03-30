from __future__ import annotations

import uuid
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator
from datetime import datetime, timezone

from app.runtime.event_stream import EVENT_STREAM
from app.runtime.event_mapper import (
    build_cancel_ack_event,
    build_error_event,
    build_progress_event,
    build_result_event,
)
from app.runtime.config import SETTINGS
from app.runtime.error_policy import classify_runtime_error
from app.runtime.executor import EXECUTOR
from app.runtime.graph_runtime import GRAPH_RUNTIME
from app.runtime.planner import PLANNER
from app.runtime.queue_scheduler import QUEUE_SCHEDULER
from app.runtime.retry_policy import classify_retry_error
from app.state.run_state_store import CitationRecord, MessageRecord, RUN_STATE_STORE, RunRecord, StepRecord, ToolCallRecord
from app.state.task_repository import TASK_REPOSITORY
from app.telemetry.audit import AUDIT_LOGGER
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


@dataclass(slots=True)
class ChatRunRequest:
    thread_id: str
    run_id: str
    trace_id: str
    user_id: str
    message: str
    mcp_servers: dict[str, dict[str, Any]]
    skip_append_user_message: bool = False
    context_until_message_id: str | None = None
    is_retry: bool = False
    retry_mode: str = "same_input"


class ChatOrchestrator:
    async def _append_user_message(self, *, thread_id: str, latest_user_message: str) -> MessageRecord:
        return await RUN_STATE_STORE.append_thread_message(
            MessageRecord(
                message_id=f"msg_user_{thread_id}_{datetime.now(timezone.utc).timestamp()}",
                thread_id=thread_id,
                role="user",
                content=latest_user_message,
            )
        )

    async def _build_conversation_context(self, *, request: ChatRunRequest) -> str:
        if request.skip_append_user_message:
            if request.context_until_message_id:
                return await RUN_STATE_STORE.build_thread_context_until_message(
                    thread_id=request.thread_id,
                    until_message_id=request.context_until_message_id,
                    max_messages=10,
                )
            return await RUN_STATE_STORE.build_thread_context(thread_id=request.thread_id, max_messages=10)

        await self._append_user_message(thread_id=request.thread_id, latest_user_message=request.message)
        return await RUN_STATE_STORE.build_thread_context(thread_id=request.thread_id, max_messages=10)

    async def run(self, request: ChatRunRequest) -> dict[str, Any]:
        active_prompt = await RUN_STATE_STORE.get_active_prompt_version(prompt_key="chat.default")
        prompt_prefix = ""
        prompt_version: int | None = None
        if active_prompt is not None:
            prompt_prefix = active_prompt.content.strip()
            prompt_version = active_prompt.version

        effective_message = request.message
        if prompt_prefix:
            effective_message = f"{prompt_prefix}\n\n{request.message}"

        await RUN_STATE_STORE.upsert_run(
            RunRecord(
                run_id=request.run_id,
                thread_id=request.thread_id,
                status="running",
                trace_id=request.trace_id,
                last_user_message=request.message,
                last_retry_mode=request.retry_mode if request.is_retry else None,
            )
        )
        EVENT_STREAM.publish(
            event_type="task.started",
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            payload={
                "user_id": request.user_id,
                "prompt_version": prompt_version,
                "is_retry": request.is_retry,
                "retry_mode": request.retry_mode if request.is_retry else None,
            },
        )

        planning_step_id = f"step_{request.run_id}_1"
        await RUN_STATE_STORE.append_step(
            StepRecord(
                step_id=planning_step_id,
                run_id=request.run_id,
                seq=1,
                step_type="planning",
                status="succeeded",
                summary="完成问题规划",
            )
        )
        EVENT_STREAM.publish_step_progress(
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            step_id=planning_step_id,
            step_type="planning",
            status="succeeded",
            input_summary=effective_message[:120],
        )

        tool_step_id = f"step_{request.run_id}_2"
        tool_call_id = f"tc_{request.run_id}_1"
        await RUN_STATE_STORE.append_tool_call(
            ToolCallRecord(
                tool_call_id=tool_call_id,
                run_id=request.run_id,
                step_id=tool_step_id,
                tool_name="web_research",
                tool_source="mcp_remote",
                status="initiated",
                input_digest=effective_message[:120],
            )
        )
        EVENT_STREAM.publish_tool_call_started(
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            tool_call_id=tool_call_id,
            step_id=tool_step_id,
            tool_name="web_research",
            tool_source="mcp_remote",
            input_digest=effective_message[:120],
        )

        conversation_context = await self._build_conversation_context(request=request)

        started = time.perf_counter()
        try:
            result = await GRAPH_RUNTIME.execute(
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                message=effective_message,
                conversation_context=conversation_context,
                mcp_servers=request.mcp_servers,
            )
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            decision = classify_retry_error(exc)
            failed_status = "failed_retryable" if decision.retryable else "failed_terminal"

            await RUN_STATE_STORE.append_step(
                StepRecord(
                    step_id=tool_step_id,
                    run_id=request.run_id,
                    seq=2,
                    step_type="tool_call",
                    status="failed",
                    summary=decision.message,
                )
            )
            await RUN_STATE_STORE.append_tool_call(
                ToolCallRecord(
                    tool_call_id=tool_call_id,
                    run_id=request.run_id,
                    step_id=tool_step_id,
                    tool_name="web_research",
                    tool_source="mcp_remote",
                    status="failed",
                    input_digest=effective_message[:120],
                    output_digest=decision.message,
                    error_code=decision.code,
                    latency_ms=duration_ms,
                )
            )
            await RUN_STATE_STORE.upsert_run(
                RunRecord(
                    run_id=request.run_id,
                    thread_id=request.thread_id,
                    status=failed_status,
                    trace_id=request.trace_id,
                    error_code=decision.code,
                    last_user_message=request.message,
                    last_retry_mode=request.retry_mode if request.is_retry else None,
                )
            )

            EVENT_STREAM.publish_tool_call_failed(
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                tool_call_id=tool_call_id,
                error_code=decision.code,
                message=decision.message,
            )
            EVENT_STREAM.publish_step_progress(
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                step_id=tool_step_id,
                step_type="tool_call",
                status="failed",
                output_summary=decision.message,
            )
            EVENT_STREAM.publish(
                event_type="task.failed",
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                payload={
                    "code": decision.code,
                    "message": decision.message,
                    "retryable": decision.retryable,
                },
            )
            AUDIT_LOGGER.write(
                actor_id=request.user_id,
                actor_role="user",
                action="chat.run.failed",
                target_type="chat_run",
                target_id=request.run_id,
                result=failed_status,
                trace_id=request.trace_id,
                run_id=request.run_id,
                thread_id=request.thread_id,
                details={
                    "error_code": decision.code,
                    "retryable": decision.retryable,
                    "tool_name": "web_research",
                },
            )

            return {
                "run_id": request.run_id,
                "status": failed_status,
                "trace_id": request.trace_id,
                "error_code": decision.code,
                "retryable": decision.retryable,
            }

        duration_ms = int((time.perf_counter() - started) * 1000)

        await RUN_STATE_STORE.append_step(
            StepRecord(
                step_id=tool_step_id,
                run_id=request.run_id,
                seq=2,
                step_type="tool_call",
                status="succeeded",
                summary="完成 web_research 调用",
            )
        )
        synthesis_step_id = f"step_{request.run_id}_3"
        await RUN_STATE_STORE.append_step(
            StepRecord(
                step_id=synthesis_step_id,
                run_id=request.run_id,
                seq=3,
                step_type="synthesis",
                status="succeeded",
                summary="完成答案合成",
            )
        )
        output_digest = ""
        if isinstance(result.tool_result, dict):
            items = result.tool_result.get("items")
            if isinstance(items, list):
                output_digest = f"found {len(items)} references"
        EVENT_STREAM.publish_tool_call_completed(
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            tool_call_id=tool_call_id,
            duration_ms=duration_ms,
            output_digest=output_digest or "completed",
        )
        EVENT_STREAM.publish_step_progress(
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            step_id=synthesis_step_id,
            step_type="synthesis",
            status="succeeded",
            output_summary=result.final_answer[:160],
        )

        for citation in result.citations:
            await RUN_STATE_STORE.append_citation(
                CitationRecord(
                    citation_id=str(citation.get("citation_id", f"ct_{request.run_id}")),
                    run_id=request.run_id,
                    source_type=str(citation.get("source_type", "web_research")),
                    source_ref=str(citation.get("source_ref", "")),
                    snippet=str(citation.get("snippet", "")),
                    confidence=float(citation.get("confidence", 0.8)),
                )
            )

        await RUN_STATE_STORE.append_thread_message(
            MessageRecord(
                message_id=f"msg_assistant_{request.run_id}",
                thread_id=request.thread_id,
                role="assistant",
                content=result.final_answer,
            )
        )

        await RUN_STATE_STORE.upsert_run(
            RunRecord(
                run_id=request.run_id,
                thread_id=request.thread_id,
                status="completed",
                trace_id=request.trace_id,
                final_answer=result.final_answer,
                error_code=None,
                last_user_message=request.message,
                last_retry_mode=request.retry_mode if request.is_retry else None,
            )
        )
        EVENT_STREAM.publish(
            event_type="final.answer",
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            payload={"answer": result.final_answer, "citations": result.citations},
        )
        AUDIT_LOGGER.write(
            actor_id=request.user_id,
            actor_role="user",
            action="chat.run.completed",
            target_type="chat_run",
            target_id=request.run_id,
            result="success",
            trace_id=request.trace_id,
            run_id=request.run_id,
            thread_id=request.thread_id,
            details={
                "tool_name": "web_research",
                "citation_count": len(result.citations),
            },
        )

        return {
            "run_id": request.run_id,
            "status": "completed",
            "trace_id": request.trace_id,
            "final_answer": result.final_answer,
            "citations": result.citations,
        }


CHAT_ORCHESTRATOR = ChatOrchestrator()
