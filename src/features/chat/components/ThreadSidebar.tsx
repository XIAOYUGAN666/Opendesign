import { useMemo, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  History,
  MessageSquare,
  Plus,
  PlugZap,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";

import { formatShortDate } from "../lib/values";
import type { ThreadSummary } from "../types";
import openDesignAgentIcon from "../../../assets/opendesign-agent-icon.png";
import "./thread-sidebar.css";

export type ThreadSidebarProps = {
  activeThreadId: string | null;
  isThreadListLoading: boolean;
  isLoading: boolean;
  onDeleteThread: (threadId: string) => void | Promise<void>;
  onNewThread: () => void;
  onRefreshThreads: () => void | Promise<void>;
  onSwitchThread: (threadId: string) => void;
  shortThreadId: (threadId: string | null) => string;
  threadListError: string;
  threadTitle: (thread: ThreadSummary) => string;
  threads: ThreadSummary[];
};

type ThreadGroup = {
  label: string;
  threads: ThreadSummary[];
};

function groupLabel(value?: string): string {
  if (!value) {
    return "更早";
  }
  const date = new Date(value);
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const startOfDate = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const dayMs = 24 * 60 * 60 * 1000;
  if (startOfDate === startOfToday) {
    return "今天";
  }
  if (startOfDate === startOfToday - dayMs) {
    return "昨天";
  }
  return "更早";
}

function groupThreads(threads: ThreadSummary[]): ThreadGroup[] {
  const groups = new Map<string, ThreadSummary[]>();
  threads.forEach((thread) => {
    const label = groupLabel(thread.state_updated_at ?? thread.updated_at);
    groups.set(label, [...(groups.get(label) ?? []), thread]);
  });
  return ["今天", "昨天", "更早"]
    .map((label) => ({ label, threads: groups.get(label) ?? [] }))
    .filter((group) => group.threads.length > 0);
}

export function ThreadSidebar({
  activeThreadId,
  isThreadListLoading,
  isLoading,
  onDeleteThread,
  onNewThread,
  onRefreshThreads,
  onSwitchThread,
  shortThreadId,
  threadListError,
  threadTitle,
  threads,
}: ThreadSidebarProps) {
  const [threadSearch, setThreadSearch] = useState("");
  const [isHistoryExpanded, setIsHistoryExpanded] = useState(true);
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
  const activeThread = useMemo(
    () => threads.find((thread) => thread.thread_id === activeThreadId),
    [activeThreadId, threads],
  );
  const groupedThreads = useMemo(() => groupThreads(visibleThreads), [visibleThreads]);
  const activeTitle = activeThread ? threadTitle(activeThread) : activeThreadId ? shortThreadId(activeThreadId) : "新聊天";
  const activeStatus = activeThread?.status ?? (isLoading ? "running" : "idle");

  async function deleteThread(thread: ThreadSummary): Promise<void> {
    const title = threadTitle(thread);
    if (!window.confirm(`删除会话「${title}」？此操作不可撤销。`)) {
      return;
    }
    await onDeleteThread(thread.thread_id);
  }

  return (
    <aside className="chat-sider" aria-label="会话侧边栏">
      <div className="sider-header">
        <div className="sider-brand">
          <img
            className="sider-brand-logo"
            data-testid="sider-brand-logo"
            src={openDesignAgentIcon}
            alt=""
            aria-hidden="true"
          />
          <div>
            <strong>OpenDesign</strong>
          </div>
        </div>
        <button type="button" className="new-chat-btn" onClick={onNewThread}>
          <Plus size={16} />
          <span>新聊天</span>
        </button>
      </div>
      <div className="sider-content">
        <nav className="workspace-nav-list" aria-label="OpenDesign 工作台导航">
          <a href="/" aria-current="page">
            <MessageSquare size={15} />
            <span>助手会话</span>
          </a>
          <a href="/connectors">
            <PlugZap size={15} />
            <span>连接器</span>
          </a>
        </nav>

        <section className="current-session-card" aria-label="当前会话">
          <div className="sider-section-title">当前会话</div>
          <strong>{activeTitle}</strong>
          <dl>
            <div>
              <dt>线程 ID</dt>
              <dd>{shortThreadId(activeThreadId)}</dd>
            </div>
            <div>
              <dt>状态</dt>
              <dd>{isLoading ? "生成中" : activeStatus}</dd>
            </div>
          </dl>
        </section>

        <section className="thread-history-region">
          <div className="sider-section-heading">
            <button
              type="button"
              className="sider-section-toggle"
              aria-expanded={isHistoryExpanded}
              aria-label={isHistoryExpanded ? "折叠历史会话" : "展开历史会话"}
              onClick={() => setIsHistoryExpanded((expanded) => !expanded)}
            >
              {isHistoryExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              <History size={13} />
              <span>历史会话</span>
            </button>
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
          {isHistoryExpanded ? (
            <>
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
              <div
                className="thread-list"
                data-testid="thread-history-list"
                data-scroll-container="true"
              >
                <div className="thread-history-scroll" data-testid="thread-history-scroll">
                  {groupedThreads.map((group) => (
                    <div className="thread-history-group" key={group.label}>
                      <div className="thread-history-group-label">{group.label}</div>
                      {group.threads.map((thread) => {
                        const title = threadTitle(thread);
                        return (
                          <div className="thread-history-row" key={thread.thread_id}>
                            <button
                              type="button"
                              className={`thread-summary thread-history-item ${
                                thread.thread_id === activeThreadId ? "is-active" : ""
                              }`}
                              onClick={() => onSwitchThread(thread.thread_id)}
                            >
                              <div>{title}</div>
                              <span>
                                {formatShortDate(thread.state_updated_at ?? thread.updated_at)} ·{" "}
                                {thread.status ?? "idle"}
                              </span>
                            </button>
                            <button
                              type="button"
                              className="thread-delete-btn"
                              aria-label={`删除会话 ${title}`}
                              title="删除会话"
                              onClick={() => void deleteThread(thread)}
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        );
                      })}
                    </div>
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
            </>
          ) : null}
        </section>
      </div>
    </aside>
  );
}
