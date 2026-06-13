import { useState } from "react";
import { ListTodo, PanelRightClose, PanelRightOpen } from "lucide-react";

import { todoStatusLabel, type AgentTodo } from "../lib/agentState";
import "./task-board.css";

const TASK_BOARD_COLLAPSED_KEY = "opendesign.task_board.collapsed";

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

function todoStats(todos: AgentTodo[]): Record<AgentTodo["status"], number> {
  return todos.reduce(
    (stats, todo) => {
      stats[todo.status] += 1;
      return stats;
    },
    { pending: 0, in_progress: 0, completed: 0 },
  );
}

export function TaskBoard({ todos }: { todos: AgentTodo[] }) {
  const [isCollapsed, setIsCollapsed] = useState(initialCollapsedState);
  const stats = todoStats(todos);

  function setCollapsed(next: boolean): void {
    window.localStorage.setItem(TASK_BOARD_COLLAPSED_KEY, String(next));
    setIsCollapsed(next);
  }

  return (
    <aside
      className={`task-board-aside ${isCollapsed ? "is-collapsed" : ""}`}
      aria-label="Current plan board"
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
          <span>{todos.length}</span>
        </div>
      ) : (
        <div className="task-board-content" data-testid="task-board-content">
          <header className="task-board-header">
            <div className="task-board-title">
              <div className="task-board-title-icon">
                <ListTodo size={16} />
              </div>
              <div>
                <span>当前计划</span>
                <h2>运行计划</h2>
              </div>
            </div>
            <div className="task-board-header-actions">
              <span className="status-badge is-muted">{todos.length} 项计划</span>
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

          <div className="task-board-stats is-current-plan" aria-label="计划统计">
            <TaskBoardStat label="待处理" value={stats.pending} />
            <TaskBoardStat label="进行中" value={stats.in_progress} />
            <TaskBoardStat label="已完成" value={stats.completed} />
          </div>

          <div className="task-board-list" aria-live="polite">
            {todos.length > 0 ? (
              todos.map((todo, index) => (
                <TaskBoardTodoRow
                  key={`${todo.status}-${todo.content}-${index}`}
                  index={index}
                  todo={todo}
                />
              ))
            ) : (
              <div className="task-board-empty">暂无当前计划</div>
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

function TaskBoardTodoRow({ index, todo }: { index: number; todo: AgentTodo }) {
  return (
    <article className={`task-board-card is-${todo.status}`}>
      <header>
        <strong>{todo.content}</strong>
        <span className={`task-board-status is-${todo.status}`}>
          {todoStatusLabel(todo.status)}
        </span>
      </header>
      <div className="task-board-card-meta">
        <span>Step {index + 1}</span>
      </div>
    </article>
  );
}
