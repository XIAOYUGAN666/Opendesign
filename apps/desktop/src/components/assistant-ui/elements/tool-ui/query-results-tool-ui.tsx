"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { FileText, Folder } from "lucide-react";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { ToolCallFrame } from "./tool-call-frame";
type QueryRow = {
  path: string;
  is_dir?: boolean;
  line?: number;
  text?: string;
};
export function readQueryRows(value: unknown): QueryRow[] | undefined {
  let parsed = value;
  if (typeof parsed === "string") {
    try {
      parsed = JSON.parse(parsed);
    } catch {
      return undefined;
    }
  }
  if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
    const record = parsed as Record<string, unknown>;
    parsed = record.entries ?? record.matches;
  }
  if (!Array.isArray(parsed)) return undefined;
  const rows: QueryRow[] = [];
  for (const item of parsed) {
    if (typeof item === "string") {
      rows.push({ path: item });
      continue;
    }
    if (!item || typeof item !== "object" || typeof item.path !== "string")
      return undefined;
    if (item.is_dir !== undefined && typeof item.is_dir !== "boolean")
      return undefined;
    if (
      item.line !== undefined &&
      (!Number.isSafeInteger(item.line) ||
        item.line < 1 ||
        typeof item.text !== "string")
    )
      return undefined;
    if (item.text !== undefined && typeof item.text !== "string")
      return undefined;
    rows.push({
      path: item.path,
      ...(item.is_dir !== undefined ? { is_dir: item.is_dir } : {}),
      ...(item.line !== undefined ? { line: item.line, text: item.text } : {}),
    });
  }
  return rows;
}
export const QueryResultsToolUI: ToolCallMessagePartComponent = (part) => {
  const rows = part.isError ? undefined : readQueryRows(part.result);
  return (
    <ToolCallFrame part={part}>
      <section className="overflow-hidden rounded-xl border bg-muted/40">
        <header className="flex items-center justify-between px-4 py-3 text-xs">
          <span>
            {part.toolName === "ls"
              ? "目录内容"
              : part.toolName === "glob"
                ? "匹配文件"
                : "内容搜索"}
          </span>
          {rows && (
            <span className="text-muted-foreground">
              已返回 {rows.length} 项
            </span>
          )}
        </header>
        <div className="space-y-1 px-4 pb-3 text-xs">
          {Object.entries(part.args).map(([key, value]) => (
            <div className="flex gap-3" key={key}>
              <span className="shrink-0 text-muted-foreground">
                {(
                  {
                    path: "范围",
                    pattern: "查询",
                    glob: "文件类型",
                    output_mode: "模式",
                  } as Record<string, string>
                )[key] ?? key}
              </span>
              <code className="break-all">
                {typeof value === "string" ? value : JSON.stringify(value)}
              </code>
            </div>
          ))}
        </div>
        <div className="max-h-[min(280px,35vh)] overflow-auto border-t px-4 py-2">
          {rows ? (
            rows.length === 0 ? (
              <p className="py-5 text-xs text-muted-foreground">
                没有找到匹配结果
              </p>
            ) : (
              rows.map((row, index) => (
                <div className="border-b py-2 last:border-0" key={index}>
                  <div className="flex items-center gap-2 text-xs">
                    {row.is_dir ? (
                      <Folder className="size-3.5 text-muted-foreground" />
                    ) : (
                      <FileText className="size-3.5 text-muted-foreground" />
                    )}
                    <code className="break-all">{row.path}</code>
                  </div>
                  {row.line !== undefined && (
                    <pre className="mt-2 whitespace-pre-wrap font-mono text-xs">
                      <span className="mr-3 text-muted-foreground">
                        {row.line}
                      </span>
                      {row.text}
                    </pre>
                  )}
                </div>
              ))
            )
          ) : (
            <ToolFallback.Result
              result={
                part.isError && part.artifact == null ? undefined : part.result
              }
              artifact={part.artifact}
            />
          )}
        </div>
        {rows && (
          <details className="border-t px-4 py-2 text-xs text-muted-foreground">
            <summary className="cursor-pointer">原始返回及完整性信息</summary>
            <ToolFallback.Result
              result={part.result}
              artifact={part.artifact}
            />
          </details>
        )}
      </section>
    </ToolCallFrame>
  );
};
