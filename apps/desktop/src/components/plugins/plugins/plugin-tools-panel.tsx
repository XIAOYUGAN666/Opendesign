"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import type { components } from "@/lib/plugins/generated/agent-contract";

type Tools = components["schemas"]["PluginToolsV2"];
type Preferences = components["schemas"]["PreferenceResponseV2"];
type Preference = components["schemas"]["ToolPreferenceV2"];

export function PluginToolsPanel({
  runtime,
  preferences,
  busy = false,
  onPreference,
}: {
  readonly runtime?: Tools;
  readonly preferences?: Preferences;
  readonly busy?: boolean;
  readonly onPreference?: (change: Preference) => void;
}) {
  const [query, setQuery] = useState("");
  const tools = (runtime?.tools ?? []).filter((tool) =>
    [tool.name, tool.title, tool.description].some((value) =>
      value?.toLocaleLowerCase().includes(query.toLocaleLowerCase()),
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
      <p className="text-xs text-muted-foreground">
        允许仍受安全硬限制、实际连接状态与审批策略约束；权限在下一新任务生效。
      </p>
      {!runtime ? (
        <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
          连接 Agent 后显示插件声明的工具。
        </p>
      ) : !tools.length ? (
        <p className="text-sm text-muted-foreground">
          {query ? "没有匹配的工具。" : "插件当前未声明工具。"}
        </p>
      ) : (
        <ul className="divide-y rounded-lg border">
          {tools.map((tool) => {
            const preference =
              preferences?.identity.packageId === runtime.identity.packageId
                ? preferences.tools.find(
                    (item) =>
                      item.nativeToolName === tool.name &&
                      item.semanticFingerprint === tool.semanticFingerprint,
                  )
                : undefined;
            return (
              <li
                key={tool.name}
                className="grid min-w-0 gap-3 px-3 py-3 text-sm lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]"
              >
                <div className="min-w-0">
                  {tool.title ? (
                    <p className="font-medium break-words">{tool.title}</p>
                  ) : null}
                  <code className="break-all text-xs">{tool.name}</code>
                  {!preference &&
                  preferences?.tools.some(
                    (item) => item.nativeToolName === tool.name,
                  ) ? (
                    <p className="text-xs text-muted-foreground">
                      工具版本或风险已变化，请重新判断权限。
                    </p>
                  ) : null}
                </div>
                <p className="break-words text-muted-foreground">
                  {tool.description || "暂无说明"}
                </p>
                <select
                  aria-label={`${tool.name} 审批偏好`}
                  className="rounded-md border bg-background px-2 py-1 text-xs"
                  disabled={busy || !preferences || !onPreference}
                  value={preference?.permission ?? "ask"}
                  onChange={(event) =>
                    onPreference?.({
                      nativeToolName: tool.name,
                      semanticFingerprint: tool.semanticFingerprint,
                      permission: event.target
                        .value as Preference["permission"],
                    })
                  }
                >
                  <option value="disabled">禁用</option>
                  <option value="ask">每次询问</option>
                  <option value="allow">允许</option>
                </select>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
