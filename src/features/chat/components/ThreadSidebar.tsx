import { useMemo, useState } from "react";
import { History, Plus, RefreshCw, Search } from "lucide-react";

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
  const [threadSearch, setThreadSearch] = useState("");
  const visibleThreads = useMemo(() => {
    const query = threadSearch.trim().toLowerCase();
    if (!query) {
      return threads;
    }
    return threads.filter((thread) =>
      [
        thread.thread_id,
        thread.status ?? "",
        threadTitle(thread),
        shortThreadId(thread.thread_id),
      ]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
  }, [shortThreadId, threadSearch, threadTitle, threads]);

  return (
    <aside className="chat-sider" aria-label="Session controls">
      <div className="sider-header">
        <div className="sider-brand">
          <div className="sider-brand-mark">OD</div>
          <div>
            <strong>OpenDesign</strong>
            <span>本地 Agent 工作台</span>
          </div>
        </div>
        <button type="button" className="new-chat-btn" onClick={onNewThread}>
          <Plus size={16} />
          <span>新聊天</span>
        </button>
      </div>
      <div className="sider-content">
        <div className="sider-section-title">Agent 服务</div>
        <div className="thread-summary is-active">
          <div>助手</div>
          <span>{assistantId}</span>
        </div>
        <div className="thread-summary">
          <div>线程</div>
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
        <label className="thread-search">
          <Search size={14} aria-hidden="true" />
          <span className="assistant-sr-only">搜索历史会话</span>
          <input
            type="search"
            value={threadSearch}
            aria-label="搜索历史会话"
            placeholder="搜索历史会话"
            onChange={(event) => setThreadSearch(event.target.value)}
          />
        </label>
        <div className="thread-list" data-testid="thread-history-list">
          {visibleThreads.map((thread) => (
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
          {threads.length > 0 && visibleThreads.length === 0 ? (
            <div className="thread-list-empty">没有匹配的会话</div>
          ) : null}
          {threadListError ? <div className="thread-list-error">{threadListError}</div> : null}
        </div>
      </div>
    </aside>
  );
}
