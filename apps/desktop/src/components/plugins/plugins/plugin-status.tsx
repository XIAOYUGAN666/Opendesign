import type {
  PluginConnectionStateV1,
  PluginViewV2,
} from "@/lib/plugins/generated/host-contract.v3";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
export function pluginDetailErrorMessage(category: string) {
  if (category === "pluginBusy")
    return "现有任务仍在使用插件。请在原会话中结束任务后重试。";
  if (category === "resultUnknown")
    return "操作结果尚未确认。请刷新状态核实，不要重复提交。";
  return pluginOperationMessage(category);
}
const connectionLabels: Record<PluginConnectionStateV1, string> = {
  unverified: "尚未验证",
  missingSecret: "缺少凭据",
  storedUnverified: "已保存，尚未验证",
  softwareUnavailable: "软件不可用",
  unsupportedSoftwareVersion: "软件版本不受支持",
  verifying: "正在验证",
  authenticationFailed: "认证失败",
  authorizationRestricted: "授权受限",
  quotaRestricted: "配额受限",
  apiAccessRestricted: "API 访问受限",
  connected: "已连接",
};
export function PluginStatus({ plugin }: { readonly plugin: PluginViewV2 }) {
  const installation = {
    installed: "已安装",
    notInstalled: "未安装",
    activationPending: "等待激活",
    repairRequired: "需要修复",
  };
  const statuses = [
    ["安装", installation[plugin.installationState]],
    ["插件", plugin.enabled ? "已启用" : "已禁用"],
    ["MCP", plugin.mcpReady ? "已就绪" : "未就绪"],
    ["工程连接", connectionLabels[plugin.connectionSettings.state]],
  ];
  return (
    <>
      <dl className="grid gap-2 text-sm sm:grid-cols-2" aria-label="插件状态">
        {statuses.map(([label, status]) => (
          <div className="rounded-md border bg-muted/30 px-3 py-2" key={label}>
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="font-medium">{status}</dd>
          </div>
        ))}
      </dl>
      {plugin.error ? (
        <p role="status" className="text-sm text-muted-foreground">
          {pluginDetailErrorMessage(plugin.error)}
        </p>
      ) : null}
    </>
  );
}
