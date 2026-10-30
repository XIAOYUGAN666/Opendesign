"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { ExternalLink, Search } from "lucide-react";
import { ToolCallFrame } from "./tool-call-frame";
import {
  ToolFallback,
  readToolMediaArtifact,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
type WebResult = {
  title: string;
  url: string;
  domain: string;
  snippet?: string;
};
export function readWebResults(value: unknown): WebResult[] | undefined {
  let parsed = value;
  if (typeof parsed === "string") {
    try {
      parsed = JSON.parse(parsed);
    } catch {
      return undefined;
    }
  }
  if (
    !parsed ||
    typeof parsed !== "object" ||
    !("results" in parsed) ||
    !Array.isArray(parsed.results)
  )
    return undefined;
  const results: WebResult[] = [];
  for (const row of parsed.results) {
    if (
      !row ||
      typeof row !== "object" ||
      typeof row.title !== "string" ||
      typeof row.url !== "string"
    )
      return undefined;
    let url: URL;
    try {
      url = new URL(row.url);
    } catch {
      return undefined;
    }
    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password
    )
      return undefined;
    const snippet =
      typeof row.snippet === "string"
        ? row.snippet
        : typeof row.content === "string"
          ? row.content
          : undefined;
    results.push({
      title: row.title,
      url: row.url,
      domain: url.hostname,
      ...(snippet !== undefined ? { snippet } : {}),
    });
  }
  return results;
}
export const WebSearchToolUI: ToolCallMessagePartComponent = (part) => {
  const results =
    part.isError || readToolMediaArtifact(part.artifact)
      ? undefined
      : readWebResults(part.result);
  return (
    <ToolCallFrame part={part}>
      <div className="space-y-3">
        <div className="flex w-fit items-center gap-2 rounded-full border bg-muted/30 px-3 py-2 text-xs">
          <Search className="size-3.5 text-muted-foreground" />
          {String(part.args.query ?? part.argsText)}
        </div>
        {results ? (
          results.length === 0 ? (
            <p className="text-xs text-muted-foreground">没有找到匹配结果</p>
          ) : (
            <div>
              {results.map((result, index) => (
                <article
                  className="space-y-1 border-b py-3 last:border-0"
                  key={index}
                >
                  <a
                    className="flex items-center gap-2 text-sm hover:underline"
                    href={result.url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <span className="grid size-4 shrink-0 place-items-center rounded bg-muted text-xs text-muted-foreground">
                      {result.domain[0].toUpperCase()}
                    </span>
                    <span>{result.title}</span>
                    <ExternalLink className="ml-auto size-3 text-muted-foreground" />
                  </a>
                  <p className="ml-6 text-xs text-muted-foreground">
                    {result.domain}
                  </p>
                  {result.snippet && (
                    <p className="ml-6 whitespace-pre-wrap text-xs text-muted-foreground">
                      {result.snippet}
                    </p>
                  )}
                </article>
              ))}
            </div>
          )
        ) : part.result === undefined ? (
          <p className="text-xs text-muted-foreground">
            {part.status.type === "running" ? "等待返回结果" : "无返回内容"}
          </p>
        ) : (
          <ToolFallback.Result
            result={
              part.isError && part.artifact == null ? undefined : part.result
            }
            artifact={part.artifact}
          />
        )}
      </div>
    </ToolCallFrame>
  );
};
