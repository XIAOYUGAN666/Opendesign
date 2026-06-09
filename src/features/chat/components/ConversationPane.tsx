import type { Ref, UIEvent } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { ArrowDown } from "lucide-react";

import type { AgentTodo, BackgroundTask, TeamMember, TeamMessage, TeamProtocol } from "../lib/agentState";
import {
  isAiMessage,
  isHumanMessage,
  messageAttachments,
  messageRenderKey,
  messageText,
} from "../lib/messages";
import type { InterruptView, ToolCallView } from "../types";
import openDesignAgentIcon from "../../../assets/opendesign-agent-icon.png";
import { MessageAttachments } from "../extensions/attachments/MessageAttachments";
import MarkdownMessage from "./MarkdownMessage";
import { RunEventsPanel } from "./RunEventsPanel";
import { ToolCallList } from "./ToolTimeline";

type PlainTextMessageProps = {
  content: string;
};

function PlainTextMessage({ content }: PlainTextMessageProps) {
  return <div className="assistant-plain-text">{content}</div>;
}

export type ConversationPaneProps = {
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
  hasRunActivity: boolean;
  isAtThreadBottom: boolean;
  isApprovalSubmitting: boolean;
  isLoading: boolean;
  isRunCancelling: boolean;
  latestRunLabel: string;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
  onScrollToBottom: () => void;
  onSelectPrompt: (value: string) => void;
  onThreadScroll: (event: UIEvent<HTMLDivElement>) => void;
  onStopRun: () => void;
  scrollRef: Ref<HTMLDivElement>;
  streamError: unknown;
  submitError: string;
  totalToolCallCount: number;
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
  backgroundTasks,
  teamMembers,
  teamMessages,
  teamProtocols,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  copyStatusMessage,
  hasRunActivity,
  isAtThreadBottom,
  isApprovalSubmitting,
  isLoading,
  isRunCancelling,
  latestRunLabel,
  onApprovalDraftChange,
  onRespondToApproval,
  onScrollToBottom,
  onSelectPrompt,
  onThreadScroll,
  onStopRun,
  scrollRef,
  streamError,
  submitError,
  totalToolCallCount,
  toolCallGroups,
  visibleMessages,
}: ConversationPaneProps) {
  return (
    <div className="assistant-thread-body">
      <section className="assistant-thread-main">
        <div className="assistant-thread-scroll" ref={scrollRef} onScroll={onThreadScroll}>
          <div className="conversation-canvas" data-testid="conversation-canvas">
            {visibleMessages.length === 0 && !hasRunActivity ? (
              <div className="assistant-empty-state">
                <img
                  className="assistant-empty-mark"
                  data-testid="assistant-empty-logo"
                  src={openDesignAgentIcon}
                  alt=""
                  aria-hidden="true"
                />
                <h2>OpenDesign Agent</h2>
                <p>工程分析、设计推演和技术问答。</p>
                <div className="assistant-empty-actions" aria-label="快捷任务">
                  <button
                    type="button"
                    onClick={() => onSelectPrompt("分析当前项目结构，指出关键模块和潜在风险。")}
                  >
                    分析当前项目结构
                  </button>
                  <button
                    type="button"
                    onClick={() => onSelectPrompt("审查当前前端页面，给出可落地的优化建议。")}
                  >
                    审查前端页面
                  </button>
                  <button
                    type="button"
                    onClick={() => onSelectPrompt("基于当前代码，制定下一步实现计划。")}
                  >
                    制定实现计划
                  </button>
                </div>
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
                const attachments = isUser ? messageAttachments(message) : [];
                if (isAssistant && !content.trim() && messageToolCalls.length === 0) {
                  return null;
                }
                return (
                  <li
                    key={messageKey}
                    className={`assistant-message-row ${
                      isUser ? "is-user is-chatgpt-bubble-row" : "is-assistant is-reading-mode-row"
                    }`}
                    data-testid="conversation-message-item"
                  >
                    {isAssistant ? (
                      <img
                        className="assistant-message-avatar"
                        data-testid="assistant-message-logo"
                        src={openDesignAgentIcon}
                        alt=""
                        aria-hidden="true"
                      />
                    ) : null}
                    <article className="assistant-message">
                      {isAssistant ? (
                        <header className="assistant-message-header">
                          <span>OpenDesign</span>
                        </header>
                      ) : null}
                      {content.trim() ? (
                        <div className="assistant-message-content">
                          {isAssistant ? (
                            <MarkdownMessage content={content} />
                          ) : (
                            <div data-testid="user-message-bubble" className="assistant-user-bubble">
                              <PlainTextMessage content={content} />
                            </div>
                          )}
                        </div>
                      ) : null}
                      {isUser && attachments.length > 0 ? (
                        <MessageAttachments attachments={attachments} />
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
                backgroundTasks={backgroundTasks}
                teamMembers={teamMembers}
                teamMessages={teamMessages}
                teamProtocols={teamProtocols}
                approvalAllows={approvalAllows}
                approvalDraftArgs={approvalDraftArgs}
                approvalDraftError={approvalDraftError}
                isApprovalSubmitting={isApprovalSubmitting}
                isLoading={isLoading}
                isRunCancelling={isRunCancelling}
                latestRunLabel={latestRunLabel}
                onApprovalDraftChange={onApprovalDraftChange}
                onRespondToApproval={onRespondToApproval}
                onStopRun={onStopRun}
                streamError={streamError}
                submitError={submitError}
                copyStatusMessage={copyStatusMessage}
                totalToolCallCount={totalToolCallCount}
                toolCalls={toolCallGroups.unassigned}
              />
            </ul>
          </div>
        </div>
        {!isAtThreadBottom ? (
          <button
            type="button"
            className="assistant-scroll-bottom"
            onClick={onScrollToBottom}
          >
            <ArrowDown size={14} />
            <span>跳到底部</span>
          </button>
        ) : null}
      </section>
    </div>
  );
}
