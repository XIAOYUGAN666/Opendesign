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
  const tools = runtime?.tools ?? [];
  const hasHighRiskTools = tools.some((tool) =>
    highRiskTools.has(tool.nativeToolName),
  );
  return (
    <section aria-labelledby="plugin-tools-title" className="space-y-3">
      <div>
        <h3 className="font-medium" id="plugin-tools-title">
          工具
        </h3>
        <p className="text-sm text-muted-foreground">
          {runtime
            ? "Agent 当前发现的工具"
            : "连接器附加到 Agent 后显示实际工具。"}
        </p>
      </div>
      {hasHighRiskTools ? (
        <p
          className="rounded-md border border-dashed p-3 text-sm"
          id="plugin-high-risk-guidance"
          role="note"
        >
          高风险工具；启用后仍按当前权限与审批策略执行。
        </p>
      ) : null}
      {tools.length ? (
        <ul className="grid gap-2 sm:grid-cols-2">
          {tools.map((tool) => (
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
          {runtime ? "Agent 当前未发现可用工具。" : "等待真实连接器发现工具。"}
        </p>
      )}
    </section>
  );
}
