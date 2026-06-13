import { Activity, CheckCircle2, Loader2, Square } from "lucide-react";

import { todoStatusLabel, type AgentTodo } from "../lib/agentState";
import type { McpRunSnapshot, SubagentCard } from "../lib/deepAgentStream";
import type { InterruptView, ToolCallView } from "../types";
import {
  ToolApprovalCard,
  ToolCallList,
  toolCallMatchesInterrupt,
  type ToolApprovalControls,
} from "./ToolTimeline";
import { SubagentActivityPanel } from "./SubagentActivityPanel";
import "./run-events-panel.css";

export type RunEventsPanelProps = {
  activeInterrupt: InterruptView | undefined;
  activeRunId: string | null;
  agentTodos: AgentTodo[];
  mcpRunSnapshot: McpRunSnapshot;
  subagents: SubagentCard[];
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
  mcpRunSnapshot,
  subagents,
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
  const mcpConnectorCount = mcpRunSnapshot.enabledMcpServers.length;
  const mcpToolGroupCount = mcpRunSnapshot.enabledToolGroups.length;
  const hasMcpRunSnapshot = mcpConnectorCount > 0 || mcpToolGroupCount > 0;
  const hasDetailedRunActivity =
    isRunCancelling ||
    Boolean(readableStreamError) ||
    Boolean(submitError) ||
    Boolean(copyStatusMessage) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    subagents.length > 0 ||
    hasMcpRunSnapshot ||
    Boolean(activeInterrupt);
  const shouldRender =
    isLoading ||
    isRunCancelling ||
    Boolean(activeRunId) ||
    Boolean(streamError) ||
    Boolean(submitError) ||
    toolCalls.length > 0 ||
    agentTodos.length > 0 ||
    subagents.length > 0 ||
    hasMcpRunSnapshot ||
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
            {subagents.length > 0 ? (
              <span className="status-badge is-muted">{`${subagents.length} 个子代理`}</span>
            ) : null}
            {mcpConnectorCount > 0 ? (
              <span className="status-badge is-muted">{`${mcpConnectorCount} 个 MCP`}</span>
            ) : null}
            {mcpToolGroupCount > 0 ? (
              <span className="status-badge is-muted">{`${mcpToolGroupCount} 个 group`}</span>
            ) : null}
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
            <section className="agent-todo-list agent-plan-list" data-testid="agent-todo-list">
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

          <SubagentActivityPanel subagents={subagents} />

          {hasMcpRunSnapshot ? (
            <section className="agent-todo-list mcp-run-snapshot" data-testid="mcp-run-snapshot">
              <header className="agent-todo-header">
                <div>
                  <span>MCP</span>
                  <strong>本次运行快照</strong>
                </div>
                <div className="run-events-status">
                  {mcpConnectorCount > 0 ? (
                    <span className="status-badge is-muted">{mcpConnectorCount} 个 server</span>
                  ) : null}
                  {mcpToolGroupCount > 0 ? (
                    <span className="status-badge is-muted">{mcpToolGroupCount} 个 group</span>
                  ) : null}
                </div>
              </header>
              <ol>
                {mcpRunSnapshot.enabledMcpServers.map((server) => (
                  <li key={`server-${server}`} className="is-completed">
                    <span className="agent-todo-marker" aria-hidden="true" />
                    <span className="agent-todo-content">{server}</span>
                    <span className="status-badge is-muted">run 级冻结</span>
                  </li>
                ))}
                {mcpRunSnapshot.enabledToolGroups.map((group) => (
                  <li key={`group-${group}`} className="is-completed">
                    <span className="agent-todo-marker" aria-hidden="true" />
                    <span className="agent-todo-content">{group}</span>
                    <span className="status-badge is-muted">run 级冻结</span>
                  </li>
                ))}
              </ol>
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
