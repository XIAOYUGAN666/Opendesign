import { stringValue } from "./values";

export type AgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

export type AgentTaskStatus = "pending" | "in_progress" | "completed" | "failed";

export type AgentTask = {
  id: string;
  subject: string;
  description: string;
  status: AgentTaskStatus;
  owner: string | null;
  worktree: string | null;
  blockedBy: string[];
  createdAt: string | undefined;
  updatedAt: string | undefined;
  isBlocked: boolean;
};

export type AgentTaskFilter =
  | "all"
  | "pending"
  | "in_progress"
  | "completed"
  | "failed"
  | "blocked";

export type BackgroundTaskStatus = "running" | "completed" | "failed";

export type BackgroundTask = {
  id: string;
  toolName: string;
  summary: string;
  status: BackgroundTaskStatus;
  createdAt: string | undefined;
  updatedAt: string | undefined;
  completedAt: string | undefined;
  output: string;
  error: string;
};

export type TeamMemberStatus = "active" | "idle" | "completed" | "failed";

export type TeamMember = {
  name: string;
  role: string;
  prompt: string;
  status: TeamMemberStatus;
  updatedAt: string | undefined;
  error: string;
};

export type TeamMessage = {
  id: string;
  fromAgent: string;
  toAgent: string;
  type: string;
  content: string;
  createdAt: string | undefined;
  consumedAt: string | undefined;
};

export type TeamProtocolType = "shutdown" | "plan_approval" | "permission_approval";

export type TeamProtocolStatus = "pending" | "approved" | "rejected";

export type TeamProtocol = {
  requestId: string;
  type: TeamProtocolType;
  sender: string;
  target: string;
  status: TeamProtocolStatus;
  payload: string;
  responseContent: string;
  createdAt: string | undefined;
  updatedAt: string | undefined;
};

export const TASK_FILTERS: Array<{ key: AgentTaskFilter; label: string }> = [
  { key: "all", label: "全部" },
  { key: "pending", label: "待处理" },
  { key: "in_progress", label: "进行中" },
  { key: "completed", label: "已完成" },
  { key: "failed", label: "失败" },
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
        worktree?: unknown;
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
      if (!["pending", "in_progress", "completed", "failed"].includes(status)) {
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
        worktree: stringValue(raw.worktree) ?? null,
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
  if (visualStatus === "failed") {
    return "失败";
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
    { all: 0, pending: 0, in_progress: 0, completed: 0, failed: 0, blocked: 0 },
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
    task.worktree ?? "",
    ...task.blockedBy,
  ]
    .join(" ")
    .toLowerCase()
    .includes(cleanQuery);
}

export function shortTaskId(taskId: string): string {
  return taskId.length > 18 ? `${taskId.slice(0, 8)}...${taskId.slice(-6)}` : taskId;
}

export function normalizeBackgroundTasks(value: unknown): BackgroundTask[] {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        id?: unknown;
        tool_name?: unknown;
        toolName?: unknown;
        summary?: unknown;
        status?: unknown;
        created_at?: unknown;
        createdAt?: unknown;
        updated_at?: unknown;
        updatedAt?: unknown;
        completed_at?: unknown;
        completedAt?: unknown;
        output?: unknown;
        error?: unknown;
      };
      const id = stringValue(raw.id);
      const toolName = stringValue(raw.tool_name) ?? stringValue(raw.toolName);
      const summary = stringValue(raw.summary);
      const status = stringValue(raw.status);
      if (!id || !toolName || !summary || !status) {
        return null;
      }
      if (!["running", "completed", "failed"].includes(status)) {
        return null;
      }

      return {
        id,
        toolName,
        summary,
        status: status as BackgroundTaskStatus,
        createdAt: stringValue(raw.created_at) ?? stringValue(raw.createdAt),
        updatedAt: stringValue(raw.updated_at) ?? stringValue(raw.updatedAt),
        completedAt: stringValue(raw.completed_at) ?? stringValue(raw.completedAt),
        output: stringValue(raw.output) ?? "",
        error: stringValue(raw.error) ?? "",
      };
    })
    .filter((task): task is BackgroundTask => Boolean(task));
}

export function backgroundTaskStatusLabel(task: BackgroundTask): string {
  if (task.status === "running") {
    return "后台运行中";
  }
  if (task.status === "failed") {
    return "后台失败";
  }
  return "后台已完成";
}

export function normalizeTeamMembers(value: unknown): TeamMember[] {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        name?: unknown;
        role?: unknown;
        prompt?: unknown;
        status?: unknown;
        updated_at?: unknown;
        updatedAt?: unknown;
        error?: unknown;
      };
      const name = stringValue(raw.name);
      const role = stringValue(raw.role);
      const status = stringValue(raw.status);
      if (!name || !role || !status) {
        return null;
      }
      if (!["active", "idle", "completed", "failed"].includes(status)) {
        return null;
      }
      return {
        name,
        role,
        prompt: stringValue(raw.prompt) ?? "",
        status: status as TeamMemberStatus,
        updatedAt: stringValue(raw.updated_at) ?? stringValue(raw.updatedAt),
        error: stringValue(raw.error) ?? "",
      };
    })
    .filter((member): member is TeamMember => Boolean(member));
}

export function normalizeTeamMessages(value: unknown): TeamMessage[] {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        id?: unknown;
        from_agent?: unknown;
        fromAgent?: unknown;
        to_agent?: unknown;
        toAgent?: unknown;
        msg_type?: unknown;
        type?: unknown;
        content?: unknown;
        created_at?: unknown;
        createdAt?: unknown;
        consumed_at?: unknown;
        consumedAt?: unknown;
      };
      const id = stringValue(raw.id);
      const fromAgent = stringValue(raw.from_agent) ?? stringValue(raw.fromAgent);
      const toAgent = stringValue(raw.to_agent) ?? stringValue(raw.toAgent);
      const type = stringValue(raw.msg_type) ?? stringValue(raw.type);
      const content = stringValue(raw.content);
      if (!id || !fromAgent || !toAgent || !type || !content) {
        return null;
      }
      return {
        id,
        fromAgent,
        toAgent,
        type,
        content,
        createdAt: stringValue(raw.created_at) ?? stringValue(raw.createdAt),
        consumedAt: stringValue(raw.consumed_at) ?? stringValue(raw.consumedAt),
      };
    })
    .filter((message): message is TeamMessage => Boolean(message));
}

export function normalizeTeamProtocols(value: unknown): TeamProtocol[] {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (!item || typeof item !== "object") {
        return null;
      }
      const raw = item as {
        request_id?: unknown;
        requestId?: unknown;
        protocol_type?: unknown;
        type?: unknown;
        sender?: unknown;
        target?: unknown;
        status?: unknown;
        payload?: unknown;
        response_content?: unknown;
        responseContent?: unknown;
        created_at?: unknown;
        createdAt?: unknown;
        updated_at?: unknown;
        updatedAt?: unknown;
      };
      const requestId = stringValue(raw.request_id) ?? stringValue(raw.requestId);
      const type = stringValue(raw.protocol_type) ?? stringValue(raw.type);
      const sender = stringValue(raw.sender);
      const target = stringValue(raw.target);
      const status = stringValue(raw.status);
      if (!requestId || !type || !sender || !target || !status) {
        return null;
      }
      if (!["shutdown", "plan_approval", "permission_approval"].includes(type)) {
        return null;
      }
      if (!["pending", "approved", "rejected"].includes(status)) {
        return null;
      }
      return {
        requestId,
        type: type as TeamProtocolType,
        sender,
        target,
        status: status as TeamProtocolStatus,
        payload: stringValue(raw.payload) ?? "",
        responseContent: stringValue(raw.response_content) ?? stringValue(raw.responseContent) ?? "",
        createdAt: stringValue(raw.created_at) ?? stringValue(raw.createdAt),
        updatedAt: stringValue(raw.updated_at) ?? stringValue(raw.updatedAt),
      };
    })
    .filter((protocol): protocol is TeamProtocol => Boolean(protocol));
}

export function teamMemberStatusLabel(member: TeamMember): string {
  if (member.status === "active") {
    return "协作中";
  }
  if (member.status === "idle") {
    return "空闲";
  }
  if (member.status === "failed") {
    return "失败";
  }
  return "已完成";
}

export function teamProtocolStatusLabel(protocol: TeamProtocol): string {
  if (protocol.status === "pending") {
    return "等待响应";
  }
  if (protocol.status === "approved") {
    return "已批准";
  }
  return "已拒绝";
}
