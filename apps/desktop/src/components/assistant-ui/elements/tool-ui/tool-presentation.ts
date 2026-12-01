import {
  Folder,
  FileSearch,
  Search,
  FileText,
  FilePenLine,
  Pencil,
  SquareTerminal,
  Globe,
  Database,
  Boxes,
  Brain,
  ListTodo,
  CircleHelp,
  Bot,
  Waypoints,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import type { MCPToolDisplay } from "@/features/chat/generated/presentation-contract";

export type PresentationPart = {
  toolName: string;
  toolCallId?: string;
  args?: Record<string, unknown>;
  status?: { type: string; reason?: string };
  isError?: boolean;
};
export type PresentationScope = {
  liveRunning?: boolean;
  descriptor?: MCPToolDisplay;
  descriptors?: readonly MCPToolDisplay[];
};

export function partitionRepeatedToolCalls<T>(
  entries: readonly T[],
  toolNameOf: (entry: T) => string | undefined,
) {
  const segments: { entries: T[]; repeated: boolean }[] = [];
  for (let start = 0; start < entries.length;) {
    const entry = entries[start]!;
    const toolName = toolNameOf(entry);
    let end = start + 1;
    while (
      toolName !== undefined &&
      end < entries.length &&
      toolNameOf(entries[end]!) === toolName
    ) {
      end++;
    }
    const repeated = end - start > 1;
    const previous = segments.at(-1);
    if (!repeated && previous?.repeated === false) {
      previous.entries.push(entry);
    } else {
      segments.push({ entries: entries.slice(start, end), repeated });
    }
    start = end;
  }
  return segments;
}

const definitions: Record<
  string,
  { Icon: LucideIcon; category: string; action: string; verb: string }
> = {
  ls: { Icon: Folder, category: "query", action: "浏览了目录", verb: "浏览" },
  glob: {
    Icon: FileSearch,
    category: "query",
    action: "查找了文件",
    verb: "查找",
  },
  grep: { Icon: Search, category: "query", action: "搜索了内容", verb: "搜索" },
  read_file: {
    Icon: FileText,
    category: "file",
    action: "读取了文件",
    verb: "读取",
  },
  write_file: {
    Icon: FilePenLine,
    category: "file",
    action: "写入了文件",
    verb: "写入",
  },
  edit_file: {
    Icon: Pencil,
    category: "edit",
    action: "编辑了文件",
    verb: "编辑",
  },
  execute: {
    Icon: SquareTerminal,
    category: "command",
    action: "运行了命令",
    verb: "运行",
  },
  web_search: {
    Icon: Globe,
    category: "web",
    action: "搜索了网页",
    verb: "搜索网页",
  },
  web_fetch: {
    Icon: Globe,
    category: "web",
    action: "读取了网页",
    verb: "读取网页",
  },
  search_knowledge: {
    Icon: Database,
    category: "knowledge",
    action: "检索了知识库",
    verb: "检索知识库",
  },
  request_user_input: {
    Icon: CircleHelp,
    category: "input",
    action: "向你提问",
    verb: "提问",
  },
  request_user_input_async: {
    Icon: CircleHelp,
    category: "input",
    action: "向你提问",
    verb: "提问",
  },
  write_todos: {
    Icon: ListTodo,
    category: "plan",
    action: "更新了计划",
    verb: "更新计划",
  },
  task: {
    Icon: Bot,
    category: "task",
    action: "调用了子智能体",
    verb: "调用子智能体",
  },
};
export function presentTool(part: PresentationPart, scope: PresentationScope) {
  const path =
    typeof part.args?.file_path === "string" ? part.args.file_path : "";
  let definition = definitions[part.toolName] ?? {
    Icon: Wrench,
    category: "unknown",
    action: "使用了工具",
    verb: "使用工具",
  };
  if (part.toolName === "read_file" && path.startsWith("/skills/"))
    definition = {
      Icon: Boxes,
      category: "skill",
      action: "读取了技能",
      verb: "读取技能",
    };
  if (part.toolName === "read_file" && path.startsWith("/memories/"))
    definition = {
      Icon: Brain,
      category: "memory",
      action: "读取了记忆",
      verb: "读取记忆",
    };
  const descriptor = scope.descriptor;
  const mcp =
    descriptor &&
    descriptor.toolCallId === part.toolCallId &&
    descriptor.adapterToolName === part.toolName
      ? descriptor
      : undefined;
  if (mcp)
    definition = {
      Icon: Waypoints,
      category: "mcp",
      action: `使用了 ${mcp.packageId}`,
      verb: mcp.title,
    };
  const failed =
    part.isError === true ||
    (part.status?.type === "incomplete" && part.status.reason !== "cancelled");
  const liveRunning =
    scope.liveRunning === true && part.status?.type === "running";
  const complete = part.status?.type === "complete" && !failed;
  const mcpTitle = mcp
    ? mcp.title === mcp.nativeToolName
      ? mcp.title.replace(/[_-]+/g, " ").replace(/^./, (c) => c.toUpperCase())
      : mcp.title
    : "";
  const ambiguous =
    mcp &&
    scope.descriptors?.some(
      (d) =>
        d.title === mcp.title &&
        (d.packageId !== mcp.packageId ||
          d.sourceIdentity !== mcp.sourceIdentity),
    );
  const samePackageAmbiguity =
    mcp &&
    scope.descriptors?.some(
      (d) =>
        d.title === mcp.title &&
        d.packageId === mcp.packageId &&
        d.sourceIdentity !== mcp.sourceIdentity,
    );
  const title =
    definition.category === "unknown"
      ? part.toolName.replace(/[_-]+/g, " ")
      : mcp
        ? `${mcpTitle}${ambiguous ? ` · ${mcp.packageId}${samePackageAmbiguity ? ` (${mcp.sourceIdentity})` : ""}` : ""}`
        : `${liveRunning ? "正在" : complete ? "已" : ""}${definition.verb}${path && /^(\/workspace\/|\/skills\/|\/memories\/)/.test(path) ? ` ${path.split("/").pop()}` : ""}`;
  return {
    ...definition,
    mcp,
    title,
    failed,
    liveRunning,
    stateLabel: liveRunning
      ? "运行中"
      : failed
        ? "失败"
        : part.status?.type === "requires-action"
          ? part.toolName === "request_user_input"
            ? "等待回答"
            : "等待审批"
          : part.status?.reason === "cancelled"
            ? "已取消"
            : part.status?.type === "running"
              ? "状态未确认"
              : "",
  };
}

export type GroupIdentity = {
  threadId: string;
  logicalRunId: string;
  branchCheckpointId: string | null;
  taskToolCallId: string | null;
  sourceMessageId: string;
  firstToolCallId: string;
};
export function toolGroupKey(identity: GroupIdentity) {
  return JSON.stringify([
    identity.threadId,
    identity.logicalRunId,
    identity.branchCheckpointId,
    identity.taskToolCallId,
    identity.sourceMessageId,
    identity.firstToolCallId,
  ]);
}
export function summarizeToolGroup(
  parts: readonly PresentationPart[],
  scope: PresentationScope,
) {
  const items = parts.map((part) =>
    presentTool(part, {
      ...scope,
      descriptor:
        scope.descriptors?.find(
          (item) =>
            item.toolCallId === part.toolCallId &&
            item.adapterToolName === part.toolName,
        ) ?? scope.descriptor,
    }),
  );
  const failedCount = items.filter((item) => item.failed).length;
  const pendingParts = parts.filter(
    (part) => part.status?.type === "requires-action",
  );
  const questionCount = pendingParts.filter(
    (part) => part.toolName === "request_user_input",
  ).length;
  const approvalCount = pendingParts.length - questionCount;
  const waitingCount = pendingParts.length;
  const cancelledCount = parts.filter(
    (part) =>
      part.status?.type === "incomplete" && part.status.reason === "cancelled",
  ).length;
  const liveRunning = items.some((item) => item.liveRunning);
  const unknown =
    parts.some((part) => part.status?.type === "running") && !liveRunning;
  const neutral =
    liveRunning ||
    unknown ||
    failedCount > 0 ||
    waitingCount > 0 ||
    cancelledCount > 0;
  const actions = new Map<string, string>();
  for (const item of items) {
    const key = item.mcp
      ? JSON.stringify([item.mcp.sourceIdentity, item.mcp.packageId])
      : item.action;
    const samePackage =
      item.mcp &&
      items.some(
        (other) =>
          other.mcp?.packageId === item.mcp?.packageId &&
          other.mcp?.sourceIdentity !== item.mcp?.sourceIdentity,
      );
    const action =
      (neutral ? item.action.replace("了", "") : item.action) +
      (samePackage ? ` (${item.mcp!.sourceIdentity})` : "");
    if (!actions.has(key)) actions.set(key, action);
  }
  const stateLabel = [
    liveRunning ? "运行中" : undefined,
    approvalCount ? `${approvalCount} 项待审批` : undefined,
    questionCount ? `${questionCount} 个待答问题` : undefined,
    failedCount ? `${failedCount} 项失败` : undefined,
    cancelledCount ? `${cancelledCount} 项取消` : undefined,
    unknown ? "状态未确认" : undefined,
  ]
    .filter(Boolean)
    .join(" · ");
  return {
    title: [...actions.values()].join("、"),
    Icon: items[0]?.Icon ?? Wrench,
    failedCount,
    waitingCount,
    cancelledCount,
    liveRunning,
    stateLabel,
  };
}
