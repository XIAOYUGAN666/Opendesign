import { useId, useState } from "react";
import { Activity, CheckCircle2, Loader2, ShieldAlert, Square } from "lucide-react";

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
import { formatToolValue } from "../lib/toolCalls";
import type { InterruptView, ToolCallView } from "../types";
import { ToolCallList } from "./ToolTimeline";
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
  latestRunLabel: string;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
  onStopRun: () => void;
  streamError: unknown;
  submitError: string;
  totalToolCallCount: number;
  toolCalls: ToolCallView[];
};

type ApprovalDecision = "approve" | "edit" | "reject";

type ApprovalCardProps = {
  activeInterrupt: InterruptView;
  approvalAllows: (decision: ApprovalDecision) => boolean;
  approvalDraftArgs: string;
  approvalDraftError: string;
  isApprovalSubmitting: boolean;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: ApprovalDecision) => void;
};

function ApprovalCard({
  activeInterrupt,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  isApprovalSubmitting,
  onApprovalDraftChange,
  onRespondToApproval,
}: ApprovalCardProps) {
  return (
    <section
      className="approval-card"
      data-testid="tool-approval-card"
      aria-busy={isApprovalSubmitting}
    >
      <div className="approval-card-icon">
        <ShieldAlert size={16} />
      </div>
      <div className="approval-card-body">
        <h3>工具调用确认</h3>
        <p>{activeInterrupt.value?.message ?? "工具调用需要确认后继续。"}</p>
        <div className="approval-card-meta">
          {activeInterrupt.value?.tool_name ?? "tool"} ·{" "}
          {activeInterrupt.value?.risk_level ?? "high"}
        </div>
        <details>
          <summary>参数</summary>
          <pre>{formatToolValue(activeInterrupt.value?.args)}</pre>
        </details>
        {approvalAllows("edit") ? (
          <label className="approval-edit-field">
            <span>编辑参数</span>
            <textarea
              value={approvalDraftArgs}
              rows={5}
              spellCheck={false}
              disabled={isApprovalSubmitting}
              onChange={(event) => onApprovalDraftChange(event.target.value)}
            />
          </label>
        ) : null}
        {approvalDraftError ? (
          <div className="approval-error" role="alert">
            {approvalDraftError}
          </div>
        ) : null}
        <div className="approval-actions">
          {approvalAllows("approve") ? (
            <button
              type="button"
              className="approval-approve"
              disabled={isApprovalSubmitting}
              onClick={() => onRespondToApproval("approve")}
            >
              批准
            </button>
          ) : null}
          {approvalAllows("edit") ? (
            <button
              type="button"
              className="approval-edit"
              disabled={isApprovalSubmitting}
              onClick={() => onRespondToApproval("edit")}
            >
              编辑后批准
            </button>
          ) : null}
          {approvalAllows("reject") ? (
            <button
              type="button"
              className="approval-reject"
              disabled={isApprovalSubmitting}
              onClick={() => onRespondToApproval("reject")}
            >
              拒绝
            </button>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function ApprovalToolGroup({
  activeInterrupt,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  isApprovalSubmitting,
  onApprovalDraftChange,
  onRespondToApproval,
}: ApprovalCardProps) {
  const contentId = useId();
  const [open, setOpen] = useState(true);

  return (
    <section className="approval-tool-group" data-testid="tool-approval-group">
      <button
        type="button"
        className="approval-tool-group-trigger"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <ShieldAlert size={15} aria-hidden="true" />
        <span>1 个工具调用</span>
        <span className="status-badge is-waiting">需要确认</span>
      </button>
      {open ? (
        <div id={contentId}>
          <ApprovalCard
            activeInterrupt={activeInterrupt}
            approvalAllows={approvalAllows}
            approvalDraftArgs={approvalDraftArgs}
            approvalDraftError={approvalDraftError}
            isApprovalSubmitting={isApprovalSubmitting}
            onApprovalDraftChange={onApprovalDraftChange}
            onRespondToApproval={onRespondToApproval}
          />
        </div>
      ) : null}
    </section>
  );
}

export function RunEventsPanel({
  activeInterrupt,
  activeRunId,
  agentTodos,
  backgroundTasks,
  teamMembers,
  teamMessages,
  teamProtocols,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  copyStatusMessage,
  isApprovalSubmitting,
  isLoading,
  isRunCancelling,
  latestRunLabel,
  onApprovalDraftChange,
  onRespondToApproval,
  onStopRun,
  streamError,
  submitError,
  totalToolCallCount,
  toolCalls,
}: RunEventsPanelProps) {
  const readableStreamError = readableError(streamError);
  const stopLabel = isRunCancelling ? "正在停止" : "停止生成";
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

          {activeInterrupt ? (
            <ApprovalToolGroup
              activeInterrupt={activeInterrupt}
              approvalAllows={approvalAllows}
              approvalDraftArgs={approvalDraftArgs}
              approvalDraftError={approvalDraftError}
              isApprovalSubmitting={isApprovalSubmitting}
              onApprovalDraftChange={onApprovalDraftChange}
              onRespondToApproval={onRespondToApproval}
            />
          ) : null}

          <ToolCallList toolCalls={toolCalls} />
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
