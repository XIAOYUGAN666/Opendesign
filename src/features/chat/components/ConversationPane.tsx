import type { Ref } from "react";
import type { BaseMessage } from "@langchain/core/messages";

import type { AgentTodo } from "../lib/agentState";
import {
  isAiMessage,
  isHumanMessage,
  messageRenderKey,
  messageText,
} from "../lib/messages";
import type { InterruptView, ToolCallView } from "../types";
import MarkdownMessage from "./MarkdownMessage";
import { RunEventsPanel } from "./RunEventsPanel";
import { ToolCallList } from "./ToolTimeline";

export type ConversationPaneProps = {
  activeInterrupt: InterruptView | undefined;
  activeRunId: string | null;
  agentTodos: AgentTodo[];
  approvalAllows: (decision: "approve" | "edit" | "reject") => boolean;
  approvalDraftArgs: string;
  approvalDraftError: string;
  hasRunActivity: boolean;
  isLoading: boolean;
  isRunCancelling: boolean;
  latestRunLabel: string;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
  onStopRun: () => void;
  scrollRef: Ref<HTMLDivElement>;
  streamError: unknown;
  submitError: string;
  toolCallGroups: {
    byMessageKey: Map<string, ToolCallView[]>;
    unassigned: ToolCallView[];
  };
  visibleMessages: BaseMessage[];
};

export function ConversationPane({
  activeInterrupt,
  activeRunId,
  agentTodos,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  hasRunActivity,
  isLoading,
  isRunCancelling,
  latestRunLabel,
  onApprovalDraftChange,
  onRespondToApproval,
  onStopRun,
  scrollRef,
  streamError,
  submitError,
  toolCallGroups,
  visibleMessages,
}: ConversationPaneProps) {
  return (
    <div className="assistant-thread-body">
      <section className="assistant-thread-main">
        <div className="assistant-thread-scroll" ref={scrollRef}>
          <div className="conversation-canvas" data-testid="conversation-canvas">
            {visibleMessages.length === 0 && !hasRunActivity ? (
              <div className="assistant-empty-state">
                <div className="assistant-empty-mark">OD</div>
                <h2>OpenDesign Agent</h2>
                <p>工程分析、设计推演和技术问答。</p>
              </div>
            ) : null}

            <ul className="assistant-message-list" data-testid="conversation-message-list">
              {visibleMessages.map((message, index) => {
                const isUser = isHumanMessage(message);
                const isAssistant = isAiMessage(message);
                if (!isUser && !isAssistant) {
                  return null;
                }
                const messageKey = messageRenderKey(message, index);
                const messageToolCalls = toolCallGroups.byMessageKey.get(messageKey) ?? [];
                const content = messageText(message);
                if (isAssistant && !content.trim() && messageToolCalls.length === 0) {
                  return null;
                }
                return (
                  <li
                    key={messageKey}
                    className={`assistant-message-row ${isUser ? "is-user" : "is-assistant"}`}
                    data-testid="conversation-message-item"
                  >
                    <div className="assistant-message-avatar">{isUser ? "你" : "AI"}</div>
                    <article className="assistant-message">
                      <header className="assistant-message-header">
                        <span>{isUser ? "你" : "OpenDesign"}</span>
                      </header>
                      {content.trim() ? (
                        <div className="assistant-message-content">
                          <MarkdownMessage content={content} />
                        </div>
                      ) : null}
                      {isAssistant ? <ToolCallList toolCalls={messageToolCalls} /> : null}
                    </article>
                  </li>
                );
              })}
              <RunEventsPanel
                activeInterrupt={activeInterrupt}
                activeRunId={activeRunId}
                agentTodos={agentTodos}
                approvalAllows={approvalAllows}
                approvalDraftArgs={approvalDraftArgs}
                approvalDraftError={approvalDraftError}
                isLoading={isLoading}
                isRunCancelling={isRunCancelling}
                latestRunLabel={latestRunLabel}
                onApprovalDraftChange={onApprovalDraftChange}
                onRespondToApproval={onRespondToApproval}
                onStopRun={onStopRun}
                streamError={streamError}
                submitError={submitError}
                toolCalls={toolCallGroups.unassigned}
              />
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
