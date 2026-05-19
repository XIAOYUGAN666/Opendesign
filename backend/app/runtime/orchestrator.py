from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.runtime.event_stream import EVENT_STREAM
from app.runtime.execution_control import execution_controller
from app.runtime.graph_runtime import GRAPH_RUNTIME
from app.runtime.retry_policy import classify_retry_error
from app.state.run_state_store import (
    RUN_STATE_STORE,
    CitationRecord,
    MessageRecord,
    RunRecord,
    StepRecord,
    ToolCallRecord,
)
from app.telemetry.audit import AUDIT_LOGGER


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
    async def _cancelled_response(self, request: ChatRunRequest) -> dict[str, Any]:
        RUN_STATE_STORE.release_retry_lock(run_id=request.run_id)
        return {
            "run_id": request.run_id,
            "status": "cancelled",
            "trace_id": request.trace_id,
            "error_code": "RUN_CANCELLED",
        }

    async def _cancel_if_requested(self, request: ChatRunRequest) -> dict[str, Any] | None:
        run = await RUN_STATE_STORE.get_run(run_id=request.run_id)
        if run is not None and run.status == "cancelled":
            execution_controller.consume_abort(request.run_id)
            return await self._cancelled_response(request)

        if not execution_controller.consume_abort(request.run_id):
            return None

        await RUN_STATE_STORE.upsert_run(
            RunRecord(
                run_id=request.run_id,
                thread_id=request.thread_id,
                status="cancelled",
                trace_id=request.trace_id,
                error_code="RUN_CANCELLED",
                last_user_message=request.message,
                last_retry_mode=request.retry_mode if request.is_retry else None,
            )
        )
        EVENT_STREAM.publish(
            event_type="cancel_ack",
            thread_id=request.thread_id,
            run_id=request.run_id,
            trace_id=request.trace_id,
            payload={"code": "RUN_CANCELLED", "message": "运行已取消"},
        )
        AUDIT_LOGGER.write(
            actor_id=request.user_id,
            actor_role="user",
            action="chat.run.cancelled",
            target_type="chat_run",
            target_id=request.run_id,
            result="cancelled",
            trace_id=request.trace_id,
            run_id=request.run_id,
            thread_id=request.thread_id,
            details={"source": "execution_controller"},
        )
        return await self._cancelled_response(request)

    async def _append_user_message(
        self,
        *,
        thread_id: str,
        latest_user_message: str,
    ) -> MessageRecord:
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
            return await RUN_STATE_STORE.build_thread_context(
                thread_id=request.thread_id,
                max_messages=10,
            )

        await self._append_user_message(
            thread_id=request.thread_id,
            latest_user_message=request.message,
        )
        return await RUN_STATE_STORE.build_thread_context(
            thread_id=request.thread_id,
            max_messages=10,
        )

    async def run(self, request: ChatRunRequest) -> dict[str, Any]:
        cancelled = await self._cancel_if_requested(request)
        if cancelled is not None:
            return cancelled

        effective_message = request.message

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

        cancelled = await self._cancel_if_requested(request)
        if cancelled is not None:
            return cancelled

        conversation_context = await self._build_conversation_context(request=request)

        cancelled = await self._cancel_if_requested(request)
        if cancelled is not None:
            return cancelled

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
            agent_step_id = f"step_{request.run_id}_2"

            await RUN_STATE_STORE.append_step(
                StepRecord(
                    step_id=agent_step_id,
                    run_id=request.run_id,
                    seq=2,
                    step_type="agent_turn",
                    status="failed",
                    summary=decision.message,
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

            EVENT_STREAM.publish_step_progress(
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                step_id=agent_step_id,
                step_type="agent_turn",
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
                    "duration_ms": duration_ms,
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

        cancelled = await self._cancel_if_requested(request)
        if cancelled is not None:
            return cancelled

        agent_step_id = f"step_{request.run_id}_2"
        await RUN_STATE_STORE.append_step(
            StepRecord(
                step_id=agent_step_id,
                run_id=request.run_id,
                seq=2,
                step_type="agent_turn",
                status="succeeded",
                summary="完成 agent 自主工具调用",
            )
        )

        for index, tool_call in enumerate(result.tool_calls, start=1):
            tool_call_id = tool_call.tool_call_id or f"tc_{request.run_id}_{index}"
            await RUN_STATE_STORE.append_tool_call(
                ToolCallRecord(
                    tool_call_id=tool_call_id,
                    run_id=request.run_id,
                    step_id=agent_step_id,
                    tool_name=tool_call.tool_name,
                    tool_source=tool_call.tool_source,
                    status=tool_call.status,
                    input_digest=tool_call.input_digest,
                    output_digest=tool_call.output_digest,
                )
            )
            EVENT_STREAM.publish_tool_call_started(
                thread_id=request.thread_id,
                run_id=request.run_id,
                trace_id=request.trace_id,
                tool_call_id=tool_call_id,
                step_id=agent_step_id,
                tool_name=tool_call.tool_name,
                tool_source=tool_call.tool_source,
                input_digest=tool_call.input_digest,
            )
            if tool_call.status == "error":
                EVENT_STREAM.publish_tool_call_failed(
                    thread_id=request.thread_id,
                    run_id=request.run_id,
                    trace_id=request.trace_id,
                    tool_call_id=tool_call_id,
                    error_code="TOOL_CALL_ERROR",
                    message=tool_call.output_digest or "工具调用失败",
                )
            else:
                EVENT_STREAM.publish_tool_call_completed(
                    thread_id=request.thread_id,
                    run_id=request.run_id,
                    trace_id=request.trace_id,
                    tool_call_id=tool_call_id,
                    duration_ms=duration_ms,
                    output_digest=tool_call.output_digest or "completed",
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
                    source_type=str(citation.get("source_type", "mcp_tool")),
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
                "tool_count": len(result.tool_calls),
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
