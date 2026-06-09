import { PlugZap } from "lucide-react";

import type { McpCapabilityDescriptor } from "../../../connectors/types";
import type { ToolCallSnapshot } from "../../lib/toolCalls";
import { formatToolValue, parseMcpToolName, truncateText } from "../../lib/toolCalls";
import { isRecord, stringValue } from "../../lib/values";

function mcpResultSummary(value: unknown): string | undefined {
  if (typeof value === "string" && value.trim()) {
    return truncateText(value.trim(), 220);
  }
  const contentBlocks = Array.isArray(value)
    ? value
    : isRecord(value) && Array.isArray(value.content)
      ? value.content
      : null;
  if (contentBlocks) {
    const text = contentBlocks
      .map((block) => {
        if (typeof block === "string") {
          return block;
        }
        if (isRecord(block)) {
          return stringValue(block.text);
        }
        return undefined;
      })
      .filter((entry): entry is string => Boolean(entry))
      .join("\n")
      .trim();
    if (text) {
      return truncateText(text, 220);
    }
  }
  if (!isRecord(value)) {
    return undefined;
  }
  for (const key of ["message", "summary", "content", "result", "status"]) {
    const text = stringValue(value[key]);
    if (text) {
      return truncateText(text, 220);
    }
  }
  return undefined;
}

export function GenericMcpToolCard({
  snapshot,
  descriptor,
}: {
  snapshot: ToolCallSnapshot;
  descriptor?: Partial<McpCapabilityDescriptor>;
}) {
  const parts = parseMcpToolName(snapshot.name);
  const title = descriptor?.display?.title || descriptor?.name || parts?.tool || snapshot.name;
  const connector = descriptor?.connector_id || parts?.server || "mcp";
  const hasOutput = snapshot.output !== undefined && snapshot.output !== null;
  const result =
    snapshot.error ||
    mcpResultSummary(snapshot.output) ||
    (hasOutput ? formatToolValue(snapshot.output) : "");

  return (
    <section
      className="grid gap-2 rounded-md border border-cyan-200/80 bg-cyan-50/60 p-3 text-xs shadow-sm"
      data-testid="generic-mcp-tool-card"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 font-bold text-cyan-700">
          <PlugZap size={13} />
          {title}
        </span>
        <span className="rounded-full border border-cyan-200 bg-white/80 px-2 py-1 font-semibold text-cyan-800">
          {connector}
        </span>
      </div>
      {descriptor?.risk_level ? (
        <span className="w-fit rounded-full border border-line/70 bg-white/80 px-2 py-1 font-semibold text-slate-600">
          {descriptor.risk_level === "read" ? "只读" : "高风险"}
        </span>
      ) : null}
      {result ? (
        <p className="m-0 rounded-md border border-cyan-200 bg-white/80 px-3 py-2 leading-5 text-slate-700">
          {truncateText(result, 220)}
        </p>
      ) : (
        <p className="m-0 text-cyan-700">MCP 工具正在执行或等待结果。</p>
      )}
    </section>
  );
}
