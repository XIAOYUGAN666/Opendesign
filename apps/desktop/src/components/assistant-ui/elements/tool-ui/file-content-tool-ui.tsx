"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { ToolCallFrame } from "./tool-call-frame";

export const ReadFileToolUI: ToolCallMessagePartComponent = (part) => (
  <ToolCallFrame part={part}>
    <section className="overflow-hidden rounded-xl border bg-muted/40">
      <header className="flex flex-wrap gap-3 px-4 py-3 text-xs">
        <span className="break-all">
          {String(part.args.file_path ?? "文件内容")}
        </span>
        <span className="text-muted-foreground">
          {part.args.offset !== undefined ? `offset ${part.args.offset}` : ""}{" "}
          {part.args.limit !== undefined ? `limit ${part.args.limit}` : ""}
        </span>
      </header>
      <div className="max-h-[min(280px,35vh)] overflow-auto px-4 pb-3">
        {part.result === undefined && (
          <p className="text-xs text-muted-foreground">
            {part.status.type === "running" ? "等待返回结果" : "无返回内容"}
          </p>
        )}
        {typeof part.result === "string" &&
        !part.isError &&
        part.artifact == null ? (
          <pre className="font-mono text-xs whitespace-pre-wrap">
            {part.result}
          </pre>
        ) : (
          <ToolFallback.Result
            result={
              part.isError && part.artifact == null ? undefined : part.result
            }
            artifact={part.artifact}
          />
        )}
      </div>
    </section>
  </ToolCallFrame>
);
export const WriteFileToolUI: ToolCallMessagePartComponent = (part) => (
  <ToolCallFrame part={part}>
    <section className="overflow-hidden rounded-xl border bg-muted/40">
      <header className="px-4 py-3 text-xs break-all">
        {String(part.args.file_path ?? "写入文件")}
      </header>
      <pre className="max-h-[min(280px,35vh)] overflow-auto px-4 pb-3 font-mono text-xs whitespace-pre-wrap">
        {typeof part.args.content === "string"
          ? part.args.content
          : part.argsText}
      </pre>
      <div className="border-t px-4 py-2 text-xs text-muted-foreground">
        {part.result === undefined && (
          <p>
            {part.status.type === "running" ? "等待返回结果" : "无返回内容"}
          </p>
        )}
        <ToolFallback.Result
          result={
            part.isError && part.artifact == null ? undefined : part.result
          }
          artifact={part.artifact}
        />
      </div>
    </section>
  </ToolCallFrame>
);
