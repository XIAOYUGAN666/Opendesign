import { Activity, CheckCircle2, Loader2, Square } from "lucide-react";

import {
  backgroundTaskStatusLabel,
  teamMemberStatusLabel,
  teamProtocolStatusLabel,
  todoStatusLabel,
  type AgentTodo,
  type BackgroundTask,
  type TeamMember,
  type TeamMessage,
  type TeamProtocol,
} from "../lib/agentState";
import type { InterruptView, ToolCallView } from "../types";
import {
  ToolApprovalCard,
  ToolCallList,
  toolCallMatchesInterrupt,
  type ToolApprovalControls,
} from "./ToolTimeline";
import "./run-events-panel.css";

export type RunEventsPanelProps = {
  activeInterrupt: InterruptView | undefined;
  activeRunId: string | null;
  agentTodos: AgentTodo[];
  backgroundTasks: BackgroundTask[];
  teamMembers: TeamMember[];
  teamMessages: TeamMessage[];
  teamProtocols: TeamProtocol[];
  approvalAllows: (decision: "approve" | "edit" | "reject") => boolean;
  approvalDraftArgs: string;
  approvalDraftError: string;
  copyStatusMessage: string;
  isApprovalSubmitting: boolean;
  isLoading: boolean;
  isRunCancelling: boolean;
  hasExternalApprovalToolCall?: boolean;
  latestRunLabel: string;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
  onStopRun: () => void;
  streamError: unknown;
  submitError: string;
  totalToolCallCount: number;
  toolCalls: ToolCallView[];
};

export function RunEventsPanel({
  activeInterrupt,
  activeRunId,
  agentTodos,
  backgroundTasks,
  teamMembers,
  teamMessages,
  teamProtocols,
  approvalAllows,
  copyStatusMessage,
  isApprovalSubmitting,
  isLoading,
  isRunCancelling,
  hasExternalApprovalToolCall = false,
  latestRunLabel,
  onRespondToApproval,
  onStopRun,
  streamError,
  submitError,
  totalToolCallCount,
  toolCalls,
}: RunEventsPanelProps) {
  const readableStreamError = readableError(streamError);
  const stopLabel = isRunCancelling ? "正在停止" : "停止生成";
  const approvalControls: ToolApprovalControls | undefined = activeInterrupt
    ? {
        activeInterrupt,
        approvalAllows,
        isApprovalSubmitting,
        onRespondToApproval,
      }
    : undefined;
  const hasToolCallForActiveApproval = approvalControls
    ? hasExternalApprovalToolCall ||
      toolCalls.some((toolCall) => toolCallMatchesInterrupt(toolCall, activeInterrupt))
    : false;
  const hasDetailedRunActivity =
    isRunCancelling ||
    Boolean(readableStreamError) ||
    Boolean(submitError) ||
    Boolean(copyStatusMessage) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    backgroundTasks.length > 0 ||
    teamMembers.length > 0 ||
    teamMessages.length > 0 ||
    teamProtocols.length > 0 ||
    Boolean(activeInterrupt);
  const shouldRender =
    isLoading ||
    isRunCancelling ||
    Boolean(activeRunId) ||
    Boolean(streamError) ||
    Boolean(submitError) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    backgroundTasks.length > 0 ||
    teamMembers.length > 0 ||
    teamMessages.length > 0 ||
    teamProtocols.length > 0 ||
    Boolean(activeInterrupt);

  if (!shouldRender) {
    return null;
  }

  if (isLoading && !hasDetailedRunActivity) {
    return (
      <li
        className="assistant-message-row is-run-events is-thinking"
        data-testid="conversation-run-events"
      >
        <span className="run-events-thinking">正在思考...</span>
      </li>
    );
  }

  return (
    <li
      className="assistant-message-row is-assistant is-run-events"
      data-testid="conversation-run-events"
    >
      <div className="assistant-message-avatar" aria-hidden="true">
        <Activity size={15} />
      </div>
      <article className="assistant-message run-events-message">
        <header className="assistant-message-header run-events-header">
          <span>执行状态</span>
          <div className="run-events-status">
            <span className={`status-badge ${isLoading ? "is-running" : "is-ready"}`}>
              {isLoading ? (
                <Loader2 size={13} className="assistant-spin" />
              ) : (
                <CheckCircle2 size={13} />
              )}
              {latestRunLabel}
            </span>
            <span className="status-badge is-muted">{`${totalToolCallCount} 个工具`}</span>
            <button
              type="button"
              className="assistant-stop-button"
              onClick={onStopRun}
              disabled={!isLoading || isRunCancelling}
              aria-label={stopLabel}
              title={stopLabel}
            >
              {isRunCancelling ? (
                <Loader2 size={13} className="assistant-spin" />
              ) : (
                <Square size={13} />
              )}
            </button>
          </div>
        </header>

        <div className="run-events-stack">
          {readableStreamError ? (
            <div className="chat-runtime-error" role="alert">
              {readableStreamError}
            </div>
          ) : null}
          {submitError ? (
            <div className="chat-runtime-error" role="alert">
              {submitError}
            </div>
          ) : null}
          {copyStatusMessage ? (
            <div className="chat-copy-status" role="status">
              {copyStatusMessage}
            </div>
          ) : null}

          {agentTodos.length > 0 ? (
            <section className="agent-todo-list" data-testid="agent-todo-list">
              <header className="agent-todo-header">
                <div>
                  <span>计划</span>
                  <strong>当前计划</strong>
                </div>
                <span className="status-badge is-muted">{agentTodos.length} 项</span>
              </header>
              <ol>
                {agentTodos.map((todo, index) => (
                  <li
                    key={`${todo.status}-${todo.content}-${index}`}
                    className={`is-${todo.status}`}
                  >
                    <span className="agent-todo-marker" aria-hidden="true" />
                    <span className="agent-todo-content">{todo.content}</span>
                    <span className={`status-badge is-${todo.status.replace("_", "-")}`}>
                      {todoStatusLabel(todo.status)}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          ) : null}

          {backgroundTasks.length > 0 ? (
            <section
              className="agent-todo-list background-task-list"
              data-testid="background-task-list"
            >
              <header className="agent-todo-header">
                <div>
                  <span>后台任务</span>
                  <strong>异步执行</strong>
                </div>
                <span className="status-badge is-muted">{backgroundTasks.length} 项</span>
              </header>
              <ol>
                {backgroundTasks.map((task) => (
                  <li key={task.id} className={`is-${task.status.replace("_", "-")}`}>
                    <span className="agent-todo-marker" aria-hidden="true" />
                    <span className="agent-todo-content">{task.summary}</span>
                    <span className={`status-badge is-${task.status.replace("_", "-")}`}>
                      {backgroundTaskStatusLabel(task)}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          ) : null}

          {teamMembers.length > 0 || teamMessages.length > 0 || teamProtocols.length > 0 ? (
            <section className="agent-todo-list team-member-list" data-testid="team-member-list">
              <header className="agent-todo-header">
                <div>
                  <span>队友</span>
                  <strong>协作状态</strong>
                </div>
                <span className="status-badge is-muted">{teamMembers.length} 位</span>
              </header>
              {teamMembers.length > 0 ? (
                <ol>
                  {teamMembers.map((member) => (
                    <li key={member.name} className={`is-${member.status.replace("_", "-")}`}>
                      <span className="agent-todo-marker" aria-hidden="true" />
                      <span className="agent-todo-content">
                        <strong>{member.name}</strong>
                        <span>{member.role}</span>
                      </span>
                      <span className={`status-badge is-${member.status.replace("_", "-")}`}>
                        {teamMemberStatusLabel(member)}
                      </span>
                    </li>
                  ))}
                </ol>
              ) : null}
              {teamProtocols.length > 0 ? (
                <>
                  <header className="agent-todo-header">
                    <div>
                      <span>协议</span>
                      <strong>请求状态</strong>
                    </div>
                    <span className="status-badge is-muted">{teamProtocols.length} 项</span>
                  </header>
                  <ol className="team-message-list">
                    {teamProtocols.slice(-3).map((protocol) => (
                      <li
                        key={protocol.requestId}
                        className={`is-${protocol.status.replace("_", "-")}`}
                      >
                        <span className="agent-todo-marker" aria-hidden="true" />
                        <span className="agent-todo-content">
                          <strong>{protocol.requestId}</strong>
                          <span>
                            {protocol.sender} → {protocol.target}
                          </span>
                        </span>
                        <span className="status-badge is-muted">{protocol.type}</span>
                        <span className={`status-badge is-${protocol.status.replace("_", "-")}`}>
                          {teamProtocolStatusLabel(protocol)}
                        </span>
                      </li>
                    ))}
                  </ol>
                </>
              ) : null}
              {teamMessages.length > 0 ? (
                <ol className="team-message-list">
                  {teamMessages.slice(-3).map((message) => (
                    <li key={message.id} className="is-completed">
                      <span className="agent-todo-marker" aria-hidden="true" />
                      <span className="agent-todo-content">
                        <strong>{message.fromAgent}</strong>
                        <span>{message.content}</span>
                      </span>
                      <span className="status-badge is-muted">{message.type}</span>
                    </li>
                  ))}
                </ol>
              ) : null}
            </section>
          ) : null}

          {approvalControls && !hasToolCallForActiveApproval ? (
            <ToolApprovalCard approval={approvalControls} />
          ) : null}

          <ToolCallList approvalControls={approvalControls} toolCalls={toolCalls} />
        </div>
      </article>
    </li>
  );
}

function readableError(error: unknown): string {
  if (!error) {
    return "";
  }
  if (error instanceof Error) {
    return error.message;
  }
  if (typeof error === "string") {
    return error;
  }
  if (typeof error === "object" && "message" in error) {
    const message = (error as { message?: unknown }).message;
    if (typeof message === "string" && message.trim()) {
      return message;
    }
  }
  try {
    return JSON.stringify(error);
  } catch {
    return String(error);
  }
}
