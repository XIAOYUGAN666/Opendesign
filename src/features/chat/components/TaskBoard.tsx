import { useMemo, useState } from "react";
import { ListTodo, PanelRightClose, PanelRightOpen, Search } from "lucide-react";

import {
  TASK_FILTERS,
  agentTaskMatchesFilter,
  agentTaskMatchesSearch,
  agentTaskStats,
  agentTaskStatusLabel,
  agentTaskVisualStatus,
  shortTaskId,
  type AgentTask,
  type AgentTaskFilter,
} from "../lib/agentState";
import { formatShortDate } from "../lib/values";
import "./task-board.css";

const TASK_BOARD_COLLAPSED_KEY = "opendesign.task_board.collapsed";
const TASK_ORDER: Record<ReturnType<typeof agentTaskVisualStatus>, number> = {
  in_progress: 0,
  blocked: 1,
  pending: 2,
  failed: 3,
  completed: 4,
  all: 5,
};

function initialCollapsedState(): boolean {
  const stored = window.localStorage.getItem(TASK_BOARD_COLLAPSED_KEY);
  if (stored === "true") {
    return true;
  }
  if (stored === "false") {
    return false;
  }
  return window.matchMedia("(max-width: 980px)").matches;
}

export function TaskBoard({ tasks }: { tasks: AgentTask[] }) {
  const [isCollapsed, setIsCollapsed] = useState(initialCollapsedState);
  const [activeFilter, setActiveFilter] = useState<AgentTaskFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const stats = useMemo(() => agentTaskStats(tasks), [tasks]);
  const visibleTasks = useMemo(
    () =>
      tasks
        .filter(
          (task) =>
            agentTaskMatchesFilter(task, activeFilter) &&
            agentTaskMatchesSearch(task, searchQuery),
        )
        .sort((first, second) => {
          const firstStatus = agentTaskVisualStatus(first);
          const secondStatus = agentTaskVisualStatus(second);
          const statusDelta = TASK_ORDER[firstStatus] - TASK_ORDER[secondStatus];
          if (statusDelta !== 0) {
            return statusDelta;
          }
          return (second.updatedAt ?? second.createdAt ?? "").localeCompare(
            first.updatedAt ?? first.createdAt ?? "",
          );
        }),
    [activeFilter, searchQuery, tasks],
  );

  function setCollapsed(next: boolean): void {
    window.localStorage.setItem(TASK_BOARD_COLLAPSED_KEY, String(next));
    setIsCollapsed(next);
  }

  return (
    <aside
      className={`task-board-aside ${isCollapsed ? "is-collapsed" : ""}`}
      aria-label="Persistent task board"
    >
      {isCollapsed ? (
        <div className="task-board-rail">
          <button
            type="button"
            className="task-board-icon-button"
            onClick={() => setCollapsed(false)}
            aria-label="展开任务看板"
            title="展开任务看板"
          >
            <PanelRightOpen size={16} />
          </button>
          <ListTodo size={17} aria-hidden="true" />
          <span>{stats.all}</span>
        </div>
      ) : (
        <div className="task-board-content" data-testid="task-board-content">
          <header className="task-board-header">
            <div className="task-board-title">
              <div className="task-board-title-icon">
                <ListTodo size={16} />
              </div>
              <div>
                <span>持久任务</span>
                <h2>任务看板</h2>
              </div>
            </div>
            <div className="task-board-header-actions">
              <span className="status-badge is-muted">{stats.all} 项任务</span>
              <button
                type="button"
                className="task-board-icon-button"
                onClick={() => setCollapsed(true)}
                aria-label="折叠任务看板"
                title="折叠任务看板"
              >
                <PanelRightClose size={16} />
              </button>
            </div>
          </header>

          <div className="task-board-stats" aria-label="任务统计">
            <TaskBoardStat label="待处理" value={stats.pending} />
            <TaskBoardStat label="进行中" value={stats.in_progress} />
            <TaskBoardStat label="已完成" value={stats.completed} />
            <TaskBoardStat label="失败" value={stats.failed} />
            <TaskBoardStat label="阻塞" value={stats.blocked} />
          </div>

          <label className="task-board-search">
            <Search size={14} aria-hidden="true" />
            <span className="task-board-sr-label">搜索任务</span>
            <input
              value={searchQuery}
              placeholder="搜索任务"
              aria-label="搜索任务"
              onChange={(event) => setSearchQuery(event.target.value)}
            />
          </label>

          <div className="task-board-filter" aria-label="任务状态筛选">
            {TASK_FILTERS.map((filter) => (
              <button
                key={filter.key}
                type="button"
                className={activeFilter === filter.key ? "is-active" : ""}
                aria-pressed={activeFilter === filter.key}
                onClick={() => setActiveFilter(filter.key)}
              >
                {filter.label}
              </button>
            ))}
          </div>

          <div className="task-board-list" aria-live="polite">
            {visibleTasks.length > 0 ? (
              visibleTasks.map((task) => <TaskBoardCard key={task.id} task={task} />)
            ) : (
              <div className="task-board-empty">
                {tasks.length === 0 ? "暂无持久任务" : "没有匹配的任务"}
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}

function TaskBoardStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="task-board-stat">
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}

function TaskBoardCard({ task }: { task: AgentTask }) {
  const visualStatus = agentTaskVisualStatus(task);
  return (
    <article className={`task-board-card is-${visualStatus}`}>
      <header>
        <strong>{task.subject}</strong>
        <span className={`task-board-status is-${visualStatus}`}>
          {agentTaskStatusLabel(task)}
        </span>
      </header>
      {task.description ? <p>{task.description}</p> : null}
      <div className="task-board-card-meta">
        <span title={task.id}>ID {shortTaskId(task.id)}</span>
        <span>
          负责人 <strong>{task.owner ?? "未分配"}</strong>
        </span>
        {task.worktree ? (
          <span>
            工作区 <strong>{task.worktree}</strong>
          </span>
        ) : null}
        <span>{formatShortDate(task.updatedAt ?? task.createdAt)}</span>
      </div>
      {task.blockedBy.length > 0 ? (
        <div className="task-board-dependencies">
          <span>依赖</span>
          <div>
            {task.blockedBy.map((dependencyId) => (
              <span key={dependencyId}>{dependencyId}</span>
            ))}
          </div>
        </div>
      ) : null}
    </article>
  );
}
