import { useMemo, useState } from "react";
import { Command, CommandInput } from "@/components/ui/command";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { CapabilityToolItem } from "@/lib/capabilityManager";
import { riskLabel, toolDisplayName } from "./McpStatusBadge";

type McpToolListProps = {
  tools: CapabilityToolItem[];
  isMutating?: boolean;
  onToggleTool?: (toolName: string, enabled: boolean) => void;
  className?: string;
};

export function McpToolList({
  tools,
  isMutating = false,
  onToggleTool,
  className,
}: McpToolListProps) {
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const visibleTools = useMemo(
    () =>
      tools.filter((tool) => {
        if (!normalizedQuery) return true;
        return [
          tool.displayName,
          tool.name,
          tool.category,
          tool.risk,
          tool.description,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase()
          .includes(normalizedQuery);
      }),
    [normalizedQuery, tools],
  );

  return (
    <section className={cn("flex min-h-0 flex-col gap-2", className)}>
      <Command shouldFilter={false} className="rounded-lg border bg-background">
        <CommandInput
          value={query}
          onValueChange={setQuery}
          placeholder="搜索 MCP 工具"
          aria-label="搜索 MCP 工具"
        />
      </Command>
      <ul
        role="list"
        aria-label="MCP 工具列表"
        className="flex max-h-72 flex-col gap-1 overflow-y-auto pr-1"
      >
        {visibleTools.map((tool) => {
          const name = toolDisplayName(tool);
          return (
            <li
              key={tool.name}
              role="listitem"
              aria-label={`${name} ${tool.enabled ? "已启用" : "已禁用"}`}
              className="rounded-lg border border-border/60 bg-background px-2.5 py-2"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium text-foreground">{name}</span>
                    <ToolPill>{riskLabel(tool.risk)}</ToolPill>
                    {tool.interrupt.required ? (
                      <ToolPill className="text-amber-700 dark:text-amber-300">
                        需要确认
                      </ToolPill>
                    ) : null}
                  </div>
                  <div className="mt-1 truncate text-xs text-muted-foreground">
                    {tool.name}
                  </div>
                  {tool.description ? (
                    <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                      {tool.description}
                    </p>
                  ) : null}
                </div>
                <Button
                  type="button"
                  size="xs"
                  variant={tool.enabled ? "outline" : "secondary"}
                  disabled={isMutating}
                  aria-pressed={tool.enabled}
                  aria-label={`${tool.enabled ? "禁用" : "启用"} ${name}`}
                  onClick={() => onToggleTool?.(tool.name, !tool.enabled)}
                >
                  {tool.enabled ? "已启用" : "已禁用"}
                </Button>
              </div>
            </li>
          );
        })}
        {visibleTools.length === 0 ? (
          <li className="py-6 text-center text-sm text-muted-foreground">
            没有匹配工具
          </li>
        ) : null}
      </ul>
    </section>
  );
}

function ToolPill({
  children,
  className,
}: {
  children: string;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "rounded-full bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground",
        className,
      )}
    >
      {children}
    </span>
  );
}
