"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Input } from "@/components/ui/input";
import type { PluginTools } from "@/lib/plugins/agent-client";

type Tool = PluginTools["tools"][number];
type Preference = Pick<Tool, "nativeToolName" | "enabled" | "approval">;
const groups = [
  { risk: "read_only", label: "只读工具" },
  { risk: "write", label: "写入工具" },
  { risk: "destructive", label: "高风险工具" },
  { risk: "unknown", label: "未知风险工具" },
] as const;

export function PluginToolsPanel({
  runtime,
  busy = false,
  onPreference,
  onGroupPreference,
}: {
  readonly runtime?: PluginTools;
  readonly busy?: boolean;
  readonly onPreference?: (
    nativeName: string,
    enabled: boolean,
    approval: Tool["approval"],
  ) => void;
  readonly onGroupPreference?: (changes: readonly Preference[]) => void;
}) {
  const [query, setQuery] = useState("");
  const visible = (runtime?.tools ?? []).filter((tool) =>
    [tool.name, tool.title, tool.description]
      .filter(Boolean)
      .some((value) =>
        value!.toLocaleLowerCase().includes(query.toLocaleLowerCase()),
      ),
  );
  return (
    <section aria-label="工具" className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-medium">
          工具{runtime ? ` (${runtime.tools.length})` : ""}
        </h3>
        {runtime?.tools.length ? (
          <Input
            aria-label="搜索工具"
            className="w-full sm:w-56"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索工具"
            type="search"
            value={query}
          />
        ) : null}
      </header>
      {!runtime ? (
        <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
          连接器附加到 Agent 后显示实际工具。
        </p>
      ) : visible.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {query ? "没有匹配的工具。" : "Agent 当前未发现可用工具。"}
        </p>
      ) : (
        <div className="space-y-3">
          {groups.map(({ risk, label }) => {
            const tools = visible.filter((tool) => tool.risk === risk);
            if (!tools.length) return null;
            return (
              <Collapsible key={risk} defaultOpen>
                <div
                  role="group"
                  aria-label={label}
                  className="rounded-lg border"
                >
                  <div className="flex items-center justify-between gap-2 rounded-t-lg bg-muted/50 px-3 py-2">
                    <CollapsibleTrigger className="flex items-center gap-2 text-sm font-medium">
                      <ChevronDown aria-hidden="true" className="size-4" />
                      {label} ({tools.length})
                    </CollapsibleTrigger>
                    {onGroupPreference ? (
                      <div className="flex gap-1">
                        <Button
                          disabled={busy}
                          onClick={() =>
                            onGroupPreference(
                              tools.map((tool) => ({
                                nativeToolName: tool.nativeToolName,
                                enabled: true,
                                approval: tool.approval,
                              })),
                            )
                          }
                          size="xs"
                          variant="ghost"
                        >
                          启用{label}
                        </Button>
                        <Button
                          disabled={busy}
                          onClick={() =>
                            onGroupPreference(
                              tools.map((tool) => ({
                                nativeToolName: tool.nativeToolName,
                                enabled: false,
                                approval: tool.approval,
                              })),
                            )
                          }
                          size="xs"
                          variant="ghost"
                        >
                          禁用{label}
                        </Button>
                      </div>
                    ) : null}
                  </div>
                  <CollapsibleContent>
                    <ul className="divide-y">
                      {tools.map((tool) => (
                        <li
                          className="grid min-w-0 gap-3 px-3 py-3 text-sm lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]"
                          key={tool.name}
                        >
                          <div className="min-w-0">
                            {tool.title ? (
                              <p className="font-medium break-words">
                                {tool.title}
                              </p>
                            ) : null}
                            <code className="break-all text-xs">
                              {tool.name}
                            </code>
                          </div>
                          <p className="break-words text-muted-foreground">
                            {tool.description || "暂无说明"}
                          </p>
                          <div className="flex items-center gap-2">
                            <input
                              aria-label={`启用 ${tool.name}`}
                              checked={tool.enabled}
                              disabled={busy}
                              onChange={(event) =>
                                onPreference?.(
                                  tool.nativeToolName,
                                  event.target.checked,
                                  tool.approval,
                                )
                              }
                              type="checkbox"
                            />
                            <select
                              aria-label={`${tool.name} 审批偏好`}
                              className="rounded-md border bg-background px-2 py-1 text-xs"
                              disabled={busy}
                              onChange={(event) =>
                                onPreference?.(
                                  tool.nativeToolName,
                                  tool.enabled,
                                  event.target.value as Tool["approval"],
                                )
                              }
                              value={tool.approval}
                            >
                              <option value="ask">每次询问</option>
                              <option value="always_allow">始终允许</option>
                              <option value="block">阻止</option>
                            </select>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </CollapsibleContent>
                </div>
              </Collapsible>
            );
          })}
        </div>
      )}
    </section>
  );
}
