"use client";

import { useState } from "react";

import type { PluginTools } from "@/lib/plugins/agent-client";

const highRiskTools = new Set([
  "run_command",
  "execute_rhinoscript_python_code",
  "execute_rhinocommon_csharp_code",
]);

export function PluginToolsView({
  runtime,
  onPreference,
  busy = false,
}: {
  readonly runtime?: PluginTools;
  readonly busy?: boolean;
  readonly onPreference?: (
    nativeName: string,
    enabled: boolean,
    approval: "ask" | "always_allow" | "block",
  ) => void;
}) {
  const [query, setQuery] = useState("");
  const tools = runtime?.tools ?? [];
  const visibleTools = tools.filter((tool) =>
    [tool.name, tool.title, tool.description]
      .filter(Boolean)
      .some((value) =>
        value!.toLocaleLowerCase().includes(query.toLocaleLowerCase()),
      ),
  );
  const hasHighRiskTools = tools.some((tool) =>
    highRiskTools.has(tool.nativeToolName),
  );
  return (
    <section aria-label="工具">
      <details className="rounded-lg border">
        <summary className="cursor-pointer px-4 py-3 marker:text-muted-foreground">
          <span className="font-medium" id="plugin-tools-title">
            工具{runtime ? ` (${tools.length})` : ""}
          </span>
          <span className="ml-2 text-sm text-muted-foreground">
            {runtime ? "查看和管理 Agent 工具" : "等待 Agent 发现工具"}
          </span>
        </summary>
        <div className="space-y-3 border-t px-4 py-4">
          {runtime && tools.length > 0 ? (
            <input
              aria-label="搜索工具"
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              onChange={(event) => setQuery(event.target.value)}
              placeholder="搜索工具名称或说明"
              type="search"
              value={query}
            />
          ) : null}
          {hasHighRiskTools ? (
            <p
              className="rounded-md border border-dashed p-3 text-sm"
              id="plugin-high-risk-guidance"
              role="note"
            >
              高风险工具；启用后仍按当前权限与审批策略执行。
            </p>
          ) : null}
          {visibleTools.length ? (
            <ul className="grid max-h-96 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
              {visibleTools.map((tool) => (
                <li
                  className="flex min-w-0 items-center gap-2 rounded-md border px-3 py-2 text-xs"
                  key={tool.name}
                >
                  <input
                    aria-label={`启用 ${tool.name}`}
                    aria-describedby={
                      highRiskTools.has(tool.nativeToolName)
                        ? "plugin-high-risk-guidance"
                        : undefined
                    }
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
                  <span className="min-w-0 flex-1">
                    {tool.title ? (
                      <span className="block truncate font-medium">
                        {tool.title}
                      </span>
                    ) : null}
                    <code className="block truncate">{tool.name}</code>
                    {tool.description ? (
                      <span className="block truncate text-muted-foreground">
                        {tool.description}
                      </span>
                    ) : null}
                  </span>
                  <select
                    aria-label={`${tool.name} 审批偏好`}
                    className="rounded border bg-background px-1 py-0.5"
                    disabled={busy}
                    onChange={(event) =>
                      onPreference?.(
                        tool.nativeToolName,
                        tool.enabled,
                        event.target.value as "ask" | "always_allow" | "block",
                      )
                    }
                    value={tool.approval}
                  >
                    <option value="ask">每次询问</option>
                    <option value="always_allow">始终允许</option>
                    <option value="block">阻止</option>
                  </select>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">
              {query
                ? "没有匹配的工具。"
                : runtime
                  ? "Agent 当前未发现可用工具。"
                  : "连接器附加到 Agent 后显示实际工具。"}
            </p>
          )}
        </div>
      </details>
    </section>
  );
}
