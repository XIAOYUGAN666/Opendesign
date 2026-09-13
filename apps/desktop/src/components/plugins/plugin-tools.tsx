import type { PluginTools } from "@/lib/plugins/agent-client";

const SIGNED_PREVIEW = [
  "health_check",
  "get_rfem_application_info",
  "inspect_rfem_api",
  "run_rfem_script",
  "get_rfem_execution",
  "write_rfem_model",
  "calculate_rfem_model",
  "read_rfem_results",
] as const;

export function PluginToolsView({
  runtime,
  onPreference,
}: {
  readonly runtime?: PluginTools;
  readonly onPreference?: (
    nativeName: string,
    enabled: boolean,
    approval: "ask" | "always_allow" | "block",
  ) => void;
}) {
  const tools = runtime?.tools ?? SIGNED_PREVIEW.map((name) => ({ name }));
  return (
    <section aria-labelledby="plugin-tools-title" className="space-y-3">
      <div>
        <h3 className="font-medium" id="plugin-tools-title">
          工具
        </h3>
        <p className="text-sm text-muted-foreground">
          {runtime ? "Agent 当前发现的工具" : "发行包签名预览中的工具"}
        </p>
      </div>
      <ul className="grid gap-2 sm:grid-cols-2">
        {tools.map((tool) => (
          <li
            className="flex items-center gap-2 rounded-md border px-3 py-2 text-xs"
            key={tool.name}
          >
            {"nativeToolName" in tool ? (
              <input
                aria-label={`启用 ${tool.name}`}
                checked={tool.enabled}
                onChange={(event) =>
                  onPreference?.(
                    tool.nativeToolName,
                    event.target.checked,
                    tool.approval,
                  )
                }
                type="checkbox"
              />
            ) : null}
            <code className="min-w-0 flex-1 truncate">{tool.name}</code>
            {"nativeToolName" in tool ? (
              <select
                aria-label={`${tool.name} 审批偏好`}
                className="rounded border bg-background px-1 py-0.5"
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
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
