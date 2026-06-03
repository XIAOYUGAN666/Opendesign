import { stringValue } from "./values";

export type AgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

export type AgentTaskStatus = "pending" | "in_progress" | "completed";

export type AgentTask = {
  id: string;
  subject: string;
  description: string;
  status: AgentTaskStatus;
  owner: string | null;
  blockedBy: string[];
  createdAt: string | undefined;
  updatedAt: string | undefined;
  isBlocked: boolean;
};

export type AgentTaskFilter = "all" | "pending" | "in_progress" | "completed" | "blocked";

export const TASK_FILTERS: Array<{ key: AgentTaskFilter; label: string }> = [
  { key: "all", label: "全部" },
  { key: "pending", label: "待处理" },
  { key: "in_progress", label: "进行中" },
  { key: "completed", label: "已完成" },
  { key: "blocked", label: "阻塞" },
];

export function normalizeAgentTodos(value: unknown): AgentTodo[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const content = stringValue((item as { content?: unknown }).content);
      const status = stringValue((item as { status?: unknown }).status);
      if (!content || !status) {
        return null;
      }
      if (!["pending", "in_progress", "completed"].includes(status)) {
        return null;
      }
      return { content, status: status as AgentTodo["status"] };
    })
    .filter((item): item is AgentTodo => Boolean(item));
}

export function todoStatusLabel(status: AgentTodo["status"]): string {
  if (status === "pending") {
    return "待处理";
  }
  if (status === "in_progress") {
    return "进行中";
  }
  return "已完成";
}

export function normalizeAgentTasks(value: unknown): AgentTask[] {
  if (!Array.isArray(value)) {
    return [];
  }

  const tasks = value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        id?: unknown;
        subject?: unknown;
        description?: unknown;
        status?: unknown;
        owner?: unknown;
        blocked_by?: unknown;
        blockedBy?: unknown;
        created_at?: unknown;
        createdAt?: unknown;
        updated_at?: unknown;
        updatedAt?: unknown;
      };
      const id = stringValue(raw.id);
      const subject = stringValue(raw.subject);
      const status = stringValue(raw.status);
      if (!id || !subject || !status) {
        return null;
      }
      if (!["pending", "in_progress", "completed"].includes(status)) {
        return null;
      }

      const rawBlockedBy = Array.isArray(raw.blocked_by)
        ? raw.blocked_by
        : Array.isArray(raw.blockedBy)
          ? raw.blockedBy
          : [];
      const blockedBy = rawBlockedBy
        .map((dependencyId) => String(dependencyId ?? "").trim())
        .filter(Boolean);
      const owner = stringValue(raw.owner) ?? null;

      return {
        id,
        subject,
        description: stringValue(raw.description) ?? "",
        status: status as AgentTaskStatus,
        owner,
        blockedBy,
        createdAt: stringValue(raw.created_at) ?? stringValue(raw.createdAt),
        updatedAt: stringValue(raw.updated_at) ?? stringValue(raw.updatedAt),
        isBlocked: false,
      };
    })
    .filter((task): task is AgentTask => Boolean(task));

  const taskById = new Map(tasks.map((task) => [task.id, task]));
  return tasks.map((task) => ({
    ...task,
    isBlocked:
      task.status === "pending" &&
      task.blockedBy.some((dependencyId) => taskById.get(dependencyId)?.status !== "completed"),
  }));
}

export function agentTaskVisualStatus(task: AgentTask): AgentTaskFilter {
  return task.isBlocked ? "blocked" : task.status;
}

export function agentTaskStatusLabel(task: AgentTask): string {
  const visualStatus = agentTaskVisualStatus(task);
  if (visualStatus === "blocked") {
    return "阻塞";
  }
  if (visualStatus === "pending") {
    return "待处理";
  }
  if (visualStatus === "in_progress") {
    return "进行中";
  }
  return "已完成";
}

export function agentTaskStats(tasks: AgentTask[]): Record<AgentTaskFilter, number> {
  return tasks.reduce<Record<AgentTaskFilter, number>>(
    (stats, task) => {
      stats.all += 1;
      stats[agentTaskVisualStatus(task)] += 1;
      return stats;
    },
    { all: 0, pending: 0, in_progress: 0, completed: 0, blocked: 0 },
  );
}

export function agentTaskMatchesFilter(task: AgentTask, filter: AgentTaskFilter): boolean {
  return filter === "all" || agentTaskVisualStatus(task) === filter;
}

export function agentTaskMatchesSearch(task: AgentTask, query: string): boolean {
  const cleanQuery = query.trim().toLowerCase();
  if (!cleanQuery) {
    return true;
  }
  return [
    task.id,
    task.subject,
    task.description,
    task.owner ?? "",
    ...task.blockedBy,
  ]
    .join(" ")
    .toLowerCase()
    .includes(cleanQuery);
}

export function shortTaskId(taskId: string): string {
  return taskId.length > 18 ? `${taskId.slice(0, 8)}...${taskId.slice(-6)}` : taskId;
}
