import { History, Plus, RefreshCw } from "lucide-react";

import { formatShortDate } from "../lib/values";
import type { ThreadSummary } from "../types";
import "./thread-sidebar.css";

export type ThreadSidebarProps = {
  activeThreadId: string | null;
  assistantId: string;
  isThreadListLoading: boolean;
  onNewThread: () => void;
  onRefreshThreads: () => void | Promise<void>;
  onSwitchThread: (threadId: string) => void;
  shortThreadId: (threadId: string | null) => string;
  threadListError: string;
  threadTitle: (thread: ThreadSummary) => string;
  threads: ThreadSummary[];
};

export function ThreadSidebar({
  activeThreadId,
  assistantId,
  isThreadListLoading,
  onNewThread,
  onRefreshThreads,
  onSwitchThread,
  shortThreadId,
  threadListError,
  threadTitle,
  threads,
}: ThreadSidebarProps) {
  return (
    <aside className="chat-sider" aria-label="Session controls">
      <div className="sider-header">
        <div className="sider-brand">
          <div className="sider-brand-mark">OD</div>
          <div>
            <strong>OpenDesign</strong>
            <span>local agent workbench</span>
          </div>
        </div>
        <button type="button" className="new-chat-btn" onClick={onNewThread}>
          <Plus size={16} />
          <span>新聊天</span>
        </button>
      </div>
      <div className="sider-content">
        <div className="sider-section-title">Agent Server</div>
        <div className="thread-summary is-active">
          <div>Assistant</div>
          <span>{assistantId}</span>
        </div>
        <div className="thread-summary">
          <div>Thread</div>
          <span>{shortThreadId(activeThreadId)}</span>
        </div>

        <div className="sider-section-heading">
          <div className="sider-section-title">
            <History size={13} />
            <span>历史会话</span>
          </div>
          <button
            type="button"
            className="sider-icon-btn"
            onClick={() => void onRefreshThreads()}
            disabled={isThreadListLoading}
            aria-label="刷新历史会话"
            title="刷新历史会话"
          >
            <RefreshCw size={14} className={isThreadListLoading ? "assistant-spin" : ""} />
          </button>
        </div>
        <div className="thread-list" data-testid="thread-history-list">
          {threads.map((thread) => (
            <button
              type="button"
              key={thread.thread_id}
              className={`thread-summary thread-history-item ${
                thread.thread_id === activeThreadId ? "is-active" : ""
              }`}
              onClick={() => onSwitchThread(thread.thread_id)}
            >
              <div>{threadTitle(thread)}</div>
              <span>
                {formatShortDate(thread.state_updated_at ?? thread.updated_at)} · {thread.status ?? "idle"}
              </span>
            </button>
          ))}
          {threads.length === 0 && !isThreadListLoading ? (
            <div className="thread-list-empty">暂无历史会话</div>
          ) : null}
          {threadListError ? <div className="thread-list-error">{threadListError}</div> : null}
        </div>
      </div>
    </aside>
  );
}
