import { CheckCircle2, Loader2, UserRoundCheck, XCircle } from "lucide-react";

import type { SubagentCard } from "../lib/deepAgentStream";

function statusLabel(status: string): string {
  if (status === "completed") {
    return "已完成";
  }
  if (status === "failed") {
    return "失败";
  }
  if (status === "interrupted") {
    return "等待确认";
  }
  return "运行中";
}

function StatusIcon({ status }: { status: string }) {
  if (status === "completed") {
    return <CheckCircle2 size={14} />;
  }
  if (status === "failed") {
    return <XCircle size={14} />;
  }
  return <Loader2 size={14} className="assistant-spin" />;
}

export function SubagentActivityPanel({ subagents }: { subagents: SubagentCard[] }) {
  if (subagents.length === 0) {
    return null;
  }
  return (
    <section className="agent-todo-list team-member-list" data-testid="subagent-activity-panel">
      <header className="agent-todo-header">
        <div>
          <span>Subagents</span>
          <strong>专业子代理</strong>
        </div>
        <span className="status-badge is-muted">{subagents.length} 个</span>
      </header>
      <ol>
        {subagents.map((subagent) => (
          <li key={subagent.id} className={`is-${subagent.status}`}>
            <span className="agent-todo-marker" aria-hidden="true">
              <UserRoundCheck size={12} />
            </span>
            <span className="agent-todo-content">
              <strong>{subagent.name}</strong>
              <span>{subagent.id}</span>
            </span>
            <span className={`status-badge is-${subagent.status}`}>
              <StatusIcon status={subagent.status} />
              {statusLabel(subagent.status)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
