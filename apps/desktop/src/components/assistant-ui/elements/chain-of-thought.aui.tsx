"use client";

import { memo, useEffect, useRef, useState, type FC } from "react";
import type { LucideIcon } from "lucide-react";
import {
  SparklesIcon,
  LoaderIcon,
  ChevronRightIcon,
  FileTextIcon,
  FilePlusIcon,
  FileEditIcon,
  Trash2Icon,
  FolderIcon,
  TerminalIcon,
  CodeIcon,
  SearchIcon,
  GlobeIcon,
  DatabaseIcon,
  TableIcon,
  BookOpenIcon,
  BotIcon,
  ListTodoIcon,
  BoxIcon,
  CalculatorIcon,
  RulerIcon,
  GitBranchIcon,
  WrenchIcon,
} from "lucide-react";
import { useAuiState } from "@assistant-ui/react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { GenerationGridIcon } from "@/components/assistant-ui/elements/loading-state";
import { cn } from "@/lib/utils";

/** 官方 GroupPart 结构定义 */
export interface GroupPart<TKey extends `group-${string}` = `group-${string}`> {
  readonly type: TKey;
  readonly status: { type: string };
  readonly indices: readonly number[];
}

export interface ChainOfThoughtProps {
  group?: GroupPart<"group-chainOfThought">;
  empty?: boolean;
  className?: string;
  children?: React.ReactNode;
}

/** 精确匹配表：常见 LangChain 工具与垂直工程工具 */
export const EXACT_TOOL_MAP: Record<string, { icon: LucideIcon; verb: string }> = {
  read_file: { icon: FileTextIcon, verb: "读取" },
  cat: { icon: FileTextIcon, verb: "读取" },
  write_file: { icon: FilePlusIcon, verb: "写入" },
  create_file: { icon: FilePlusIcon, verb: "写入" },
  edit_file: { icon: FileEditIcon, verb: "修改" },
  replace_content: { icon: FileEditIcon, verb: "修改" },
  replace_file_content: { icon: FileEditIcon, verb: "修改" },
  delete_file: { icon: Trash2Icon, verb: "删除" },
  delete: { icon: Trash2Icon, verb: "删除" },
  ls: { icon: FolderIcon, verb: "浏览目录" },
  list_dir: { icon: FolderIcon, verb: "浏览目录" },
  execute: { icon: TerminalIcon, verb: "执行" },
  run_command: { icon: TerminalIcon, verb: "执行" },
  bash: { icon: TerminalIcon, verb: "执行" },
  shell: { icon: TerminalIcon, verb: "执行" },
  python: { icon: CodeIcon, verb: "运行代码" },
  code_interpreter: { icon: CodeIcon, verb: "运行代码" },
  web_search: { icon: SearchIcon, verb: "检索" },
  tavily: { icon: SearchIcon, verb: "检索" },
  google_search: { icon: SearchIcon, verb: "检索" },
  exa: { icon: SearchIcon, verb: "检索" },
  fetch_url: { icon: GlobeIcon, verb: "访问网页" },
  read_url_content: { icon: GlobeIcon, verb: "访问网页" },
  browse: { icon: GlobeIcon, verb: "访问网页" },
  sql_query: { icon: DatabaseIcon, verb: "查询数据" },
  database: { icon: DatabaseIcon, verb: "查询数据" },
  query_bigquery: { icon: DatabaseIcon, verb: "查询数据" },
  read_sheets: { icon: TableIcon, verb: "分析表格" },
  excel: { icon: TableIcon, verb: "分析表格" },
  pandas: { icon: TableIcon, verb: "分析表格" },
  retriever: { icon: BookOpenIcon, verb: "检索知识库" },
  vector_search: { icon: BookOpenIcon, verb: "检索知识库" },
  similarity_search: { icon: BookOpenIcon, verb: "检索知识库" },
  knowledge_base: { icon: BookOpenIcon, verb: "检索知识库" },
  task: { icon: BotIcon, verb: "派发任务" },
  spawn_subagent: { icon: BotIcon, verb: "派发任务" },
  delegate: { icon: BotIcon, verb: "派发任务" },
  write_todos: { icon: ListTodoIcon, verb: "规划待办" },
  todo_list: { icon: ListTodoIcon, verb: "规划待办" },
  calculate_structure: { icon: CalculatorIcon, verb: "计算受力" },
  inspect_geometry: { icon: RulerIcon, verb: "测量几何" },
};

/** 前缀语义推断规则 */
export const PREFIX_RULES: { pattern: RegExp; icon: LucideIcon; verb: string }[] = [
  { pattern: /^(read|cat|view|get_file)/i, icon: FileTextIcon, verb: "读取" },
  { pattern: /^(write|create|save|append)/i, icon: FilePlusIcon, verb: "写入" },
  { pattern: /^(edit|modify|patch|replace|update)/i, icon: FileEditIcon, verb: "修改" },
  { pattern: /^(delete|remove|rm|drop)/i, icon: Trash2Icon, verb: "删除" },
  { pattern: /^(list|ls|dir|scan)/i, icon: FolderIcon, verb: "浏览" },
  { pattern: /^(run|exec|execute|bash|cmd|shell|powershell)/i, icon: TerminalIcon, verb: "执行" },
  { pattern: /^(search|query|find|lookup|get)/i, icon: SearchIcon, verb: "查询" },
  { pattern: /^(web|browse|fetch|http|url)/i, icon: GlobeIcon, verb: "访问" },
  { pattern: /^(calc|calculate|compute|eval|math)/i, icon: CalculatorIcon, verb: "计算" },
  { pattern: /^(rfem|rhino|cad|draw|mesh|geometry|structure|model)/i, icon: BoxIcon, verb: "建模" },
  { pattern: /^(task|agent|delegate|subagent)/i, icon: BotIcon, verb: "派发" },
  { pattern: /^(todo|plan|schedule)/i, icon: ListTodoIcon, verb: "规划" },
  { pattern: /^(git|commit|push|pull|branch)/i, icon: GitBranchIcon, verb: "同步" },
];

/** 三级解析工具图标与状态动词 */
export function getToolVisualMeta(
  toolName: string,
  isRunning: boolean,
): {
  icon: LucideIcon;
  verb: string;
  displayText: string;
} {
  // 1. 精确匹配
  const exact = EXACT_TOOL_MAP[toolName];
  if (exact) {
    const verbPrefix = isRunning ? `正在${exact.verb}` : `已${exact.verb}`;
    return {
      icon: exact.icon,
      verb: exact.verb,
      displayText: `${verbPrefix} ${toolName}`,
    };
  }

  // 2. 语义前缀推断
  for (const rule of PREFIX_RULES) {
    if (rule.pattern.test(toolName)) {
      const verbPrefix = isRunning ? `正在${rule.verb}` : `已${rule.verb}`;
      return {
        icon: rule.icon,
        verb: rule.verb,
        displayText: `${verbPrefix} ${toolName}`,
      };
    }
  }

  // 3. 通用安全兜底
  const fallbackVerb = "调用";
  const verbPrefix = isRunning ? "正在调用" : "已调用";
  return {
    icon: WrenchIcon,
    verb: fallbackVerb,
    displayText: `${verbPrefix} ${toolName}`,
  };
}

/** 深度思考步骤单行组件 */
export const ReasoningStepItem: FC<{
  part: any;
  overallRunning?: boolean;
}> = ({ part, overallRunning: _overallRunning }) => {
  const isRunning = part.status?.type === "running";
  const [open, setOpen] = useState(false);
  const startTimeRef = useRef<number>(Date.now());
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!isRunning) return;
    const update = () => {
      setElapsed(Math.max(0, Math.floor((Date.now() - startTimeRef.current) / 1000)));
    };
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [isRunning]);

  const label = isRunning
    ? `深度思考 (${elapsed}s)`
    : `深度思考 (${elapsed > 0 ? `${elapsed}s` : "已完成"})`;

  return (
    <div className="text-[13px]">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex items-center gap-1.5 text-foreground/75 hover:text-foreground transition-colors cursor-pointer outline-none select-none py-0.5"
      >
        <SparklesIcon
          className={cn(
            "size-3.5 shrink-0 text-primary/80",
            isRunning && "animate-pulse text-blue-500",
          )}
        />
        <span className={cn("leading-none", isRunning && "shimmer")}>{label}</span>
        <ChevronRightIcon
          className={cn(
            "size-3 opacity-60 transition-transform duration-200",
            open && "rotate-90",
          )}
        />
      </button>
      {open && part.text && (
        <div className="ps-5 pt-1.5 pb-1 text-sm text-muted-foreground border-s border-border/30 ms-1.5 my-1">
          <div className="whitespace-pre-wrap font-mono text-xs leading-relaxed opacity-90">
            {part.text}
          </div>
        </div>
      )}
    </div>
  );
};

/** 工具调用步骤单行组件 */
export const ToolStepItem: FC<{
  part: any;
}> = ({ part }) => {
  const isRunning = part.status?.type === "running";
  const [open, setOpen] = useState(false);
  const meta = getToolVisualMeta(part.toolName ?? "unknown", isRunning);
  const Icon = meta.icon;

  const hasDetails =
    (part.args !== undefined && Object.keys(part.args ?? {}).length > 0) ||
    part.result !== undefined;

  return (
    <div className="text-[13px]">
      <button
        type="button"
        disabled={!hasDetails}
        onClick={() => hasDetails && setOpen((prev) => !prev)}
        className={cn(
          "flex items-center gap-1.5 text-foreground/75 transition-colors outline-none select-none py-0.5",
          hasDetails ? "hover:text-foreground cursor-pointer" : "cursor-default",
        )}
      >
        <Icon
          className={cn(
            "size-3.5 shrink-0 text-foreground/60",
            isRunning && "animate-spin text-blue-500",
          )}
        />
        <span className={cn("leading-none", isRunning && "shimmer")}>
          {meta.displayText}
        </span>
        {hasDetails && (
          <ChevronRightIcon
            className={cn(
              "size-3 opacity-60 transition-transform duration-200",
              open && "rotate-90",
            )}
          />
        )}
      </button>
      {open && hasDetails && (
        <div className="ps-5 pt-1.5 pb-1 space-y-1.5 text-xs text-muted-foreground border-s border-border/30 ms-1.5 my-1 font-mono">
          {part.args !== undefined && (
            <div className="bg-muted/30 rounded p-1.5 overflow-x-auto max-h-36">
              <span className="font-sans text-[11px] text-muted-foreground/70 block mb-0.5">
                参数:
              </span>
              <pre>{typeof part.args === "string" ? part.args : JSON.stringify(part.args, null, 2)}</pre>
            </div>
          )}
          {part.result !== undefined && (
            <div className="bg-muted/30 rounded p-1.5 overflow-x-auto max-h-36">
              <span className="font-sans text-[11px] text-muted-foreground/70 block mb-0.5">
                结果:
              </span>
              <pre>
                {typeof part.result === "string"
                  ? part.result
                  : JSON.stringify(part.result, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export const ChainOfThought: FC<ChainOfThoughtProps> = memo(function ChainOfThought({
  group,
  empty = false,
  className,
  children,
}) {
  const parts = useAuiState((s) => s.message.parts);
  const messageStatus = useAuiState((s) => s.message.status);

  // 运行中判断：由 empty 标记或 group 状态决定
  const isRunning = empty || group?.status?.type === "running" || messageStatus?.type === "running";

  // 耗时计时器
  const startTimeRef = useRef<number>(Date.now());
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!isRunning) return;
    const update = () => {
      setElapsed(Math.max(0, Math.floor((Date.now() - startTimeRef.current) / 1000)));
    };
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [isRunning]);

  // 运行中强制展开且不可折叠；完成后默认自动收起，允许用户自由点击切换
  const [userOpen, setUserOpen] = useState(false);
  const isOpen = isRunning ? true : userOpen;

  // 提取属于当前思维链群组的 parts（供无 children 传入时的回退兼容）
  const groupParts = (group?.indices ?? []).map((idx) => parts[idx]).filter(Boolean);

  return (
    <Collapsible
      open={isOpen}
      onOpenChange={(next) => {
        if (!isRunning) {
          setUserOpen(next);
        }
      }}
      className={cn("w-full mb-2", className)}
      data-slot="chain-of-thought"
    >
      {/* 顶部状态栏 / 折叠触发条：结束后整行作为触发按钮 */}
      {!isRunning ? (
        <CollapsibleTrigger
          className="flex items-center justify-between w-full py-1 px-1.5 rounded-md text-[13px] text-muted-foreground hover:text-foreground hover:bg-foreground/[0.04] transition-colors cursor-pointer outline-none select-none text-left"
          aria-label={isOpen ? "收起思维链" : "展开思维链"}
        >
          <span className="font-mono tabular-nums leading-none">用时 {elapsed}s</span>
          <ChevronRightIcon
            className={cn(
              "size-3.5 opacity-70 transition-transform duration-200",
              isOpen && "rotate-90",
            )}
          />
        </CollapsibleTrigger>
      ) : (
        <div className="flex items-center justify-between w-full py-1 px-1.5 text-[13px] text-muted-foreground select-none">
          <span className="font-mono tabular-nums leading-none">用时 {elapsed}s</span>
        </div>
      )}

      {/* 展开内容区：官方标准 ps-2 缩进排列 */}
      <CollapsibleContent className="outline-none">
        <div className="flex flex-col gap-1.5 ps-2 pt-1 pb-1">
          {children ??
            groupParts.map((part, index) => {
              if (part.type === "reasoning") {
                return (
                  <ReasoningStepItem
                    key={`reasoning-${index}`}
                    part={part}
                    overallRunning={isRunning}
                  />
                );
              }
              if (part.type === "tool-call") {
                return <ToolStepItem key={`tool-${index}`} part={part} />;
              }
              return null;
            })}

          {/* 末尾等待态：运行态常驻在末尾，九宫格点阵动态图标，严禁带省略号 */}
          {isRunning && (
            <div
              data-slot="chain-of-thought-waiting"
              className="flex items-center gap-2 text-[13px] text-muted-foreground ps-0.5 pt-0.5"
            >
              <GenerationGridIcon className="opacity-75" />
              <span className="shimmer leading-none">正在思考中</span>
            </div>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
});

ChainOfThought.displayName = "ChainOfThought";
