import type { PluginError } from "@/lib/plugins/generated/host-contract.v3";
import type { PluginConnectionStateV1 } from "@/lib/plugins/generated/host-contract.v3";
import type { PluginViewV2 } from "@/lib/plugins/generated/host-contract.v3";

export function pluginConnectionStatus(plugin: PluginViewV2): string {
  if (plugin.installationState === "notInstalled")
    return pluginConnectionMessage(plugin.connectionSettings.state);
  if (plugin.installationState === "repairRequired") return "需要修复";
  if (!plugin.enabled) return "已停用";
  if (
    plugin.packageId === "rhino" &&
    plugin.installationState === "activationPending"
  )
    return "等待连接";
  if (
    plugin.connectionSettings.state === "connected" &&
    plugin.packageId === "dlubal-rfem" &&
    plugin.connectionSettings.observation?.freshness !== "fresh"
  )
    return "待确认";
  if (
    plugin.packageId === "rhino" &&
    plugin.connectionSettings.state === "unverified"
  )
    return "等待连接";
  return pluginConnectionMessage(plugin.connectionSettings.state);
}

export function pluginConnectionMessage(
  state: PluginConnectionStateV1,
): string {
  return {
    unverified: "连接尚未验证",
    missingSecret: "需要配置必需凭据",
    storedUnverified: "凭据已保存，待验证",
    softwareUnavailable: "软件或 API 服务暂不可用，请检查软件状态及网络连接",
    unsupportedSoftwareVersion: "软件构建不兼容",
    verifying: "正在验证连接",
    authenticationFailed: "认证失败，请检查凭据",
    authorizationRestricted: "API 授权受限",
    quotaRestricted: "API 配额受限",
    apiAccessRestricted: "API 访问受限，原因尚不能进一步区分",
    connected: "已连接",
  }[state];
}

export function pluginConfigurationError(error: unknown): string {
  const category =
    error && typeof error === "object" && "category" in error
      ? error.category
      : "resultUnknown";
  if (category === "pluginBusy")
    return "现有任务仍在使用插件。凭据和资源保持原状，请在原会话结束任务后重试。";
  if (category === "missingSecret") return "请先保存插件必需凭据，再验证连接。";
  if (category === "resultUnknown" || category === "hostUnavailable")
    return "操作结果尚未确认。请读回状态核实，不要重复提交；连接尚未验证。";
  return pluginOperationMessage(
    typeof category === "string" ? category : "resultUnknown",
  );
}

/** Safe, actionable guidance for the closed Host error union. */
export const pluginOperationGuidance: Record<PluginError, string> = {
  revisionConflict: "插件状态已变化，请刷新后重试。",
  missingSecret: "请先保存插件必需凭据。",
  secretStoreUnavailable: "Windows 凭据管理器当前不可用。",
  secretStateUnknown: "无法确认凭据状态，请重试。",
  invalidContract:
    "插件请求、签名发布信息或工程软件返回的数据不符合预期。请刷新插件状态后重试；如果仍失败，请检查插件诊断。",
  untrustedRelease: "发布者签名校验失败，请确认发行目录来自可信渠道。",
  releaseExpired: "该发布已过期，请等待新的签名发布。",
  releaseRevoked: "该发布已被撤销，请刷新发行目录。",
  downgradeRejected: "该发布低于已安装版本，已拒绝降级。",
  artifactMismatch:
    "插件制品或原生组件与已验证的发行记录不一致，请检查插件状态。",
  unsafeArchive: "安装包结构不安全，已拒绝解压。",
  tampered: "已安装内容与发布记录不一致，请使用明确的修复操作。",
  storageUnavailable: "无法写入插件数据目录，请检查磁盘空间与权限。",
  downloadFailed:
    "无法连接 GitHub 下载安装包。请确认本机网络或代理可访问 github.com 与 release-assets.githubusercontent.com，然后重试。",
  downloadRejected:
    "下载来源返回了非预期响应，请稍后重试；若持续出现，请检查网络代理是否中断了下载。",
  operationCancelled: "操作已取消。",
  operationInterrupted: "上次安装因 OpenDesign 关闭而中断，请重试。",
  hostAlreadyRunning: "已有另一个 Provider 实例在运行。",
  providerStartFailed: "Provider 启动失败，请检查插件状态后重试。",
  providerExited: "Provider 进程已退出，请使用插件页面的重试操作恢复连接。",
  portInUse: "首选端口被占用，可点击“重新分配端口”。",
  pluginBusy: "插件仍有在途操作，请稍后重试。",
  agentUnavailable: "Agent Server 未连接，请先恢复 Agent Server 连接。",
  attachmentRejected: "插件服务连接已失效，请重新连接。",
  catalogUnavailable: "当前环境没有可用的签名发布，请刷新发行目录后重试。",
  unsupportedOperation: "当前插件不支持此操作。",
  unsupportedRhinoVersion:
    "此 Rhino 版本不受支持。请使用受支持的 Rhino 8 版本，再重试插件操作。",
  yakUnavailable:
    "未能通过 Rhino Yak 安装器管理内插件。请修复 Rhino 安装后再显式重试。",
  nativePackageFailed:
    "Rhino 内插件安装或卸载未完成。请在 Rhino 中检查包状态，再从此页面显式重试。",
  bridgeRejected:
    "未能连接到 Rhino 桥接插件，Rhino 未响应本次连接请求。",
  bridgeIncompatible:
    "Rhino 内插件与当前管理器发布不兼容。请更新应用，并手动重新打开 Rhino。",
  toolCatalogMismatch:
    "Agent 发现的工具与签名发布目录不一致，工具已关闭。请刷新插件状态并更新到匹配的签名发布。",
  resultUnknown:
    "该操作可能已经执行。请先检查工程软件中的模型和文档结果；确认状态前不要再次提交同一操作。",
};

const lifecycleGuidance = {
  activationPending:
    "Rhino 内插件已完成安装，但当前 Rhino 进程需重新加载。请手动关闭并重新打开 Rhino；管理器不会启动或重启 Rhino。",
  waitingForRhino:
    "正在等待 Rhino 内插件注册连接。若 Rhino 已打开，请先保存工作，再手动重启 Rhino 以加载内插件。",
  repairRequired:
    "Rhino 内插件状态需要修复。选择“重试”重新核对并恢复；配置会保留，管理器不会删除数据或启动 Rhino。",
} as const;

export function pluginLifecycleMessage(state: string): string {
  return (
    lifecycleGuidance[state as keyof typeof lifecycleGuidance] ??
    "插件状态已变化，请刷新后查看当前状态。"
  );
}

export function pluginOperationMessage(category: string): string {
  const guidance =
    pluginOperationGuidance[category as PluginError] ??
    "请重试或查看插件诊断。";
  return `操作未完成：${guidance}`;
}

export function pluginDetailErrorMessage(category: string) {
  if (category === "pluginBusy")
    return "现有任务仍在使用插件。请在原会话中结束任务后重试。";
  if (category === "resultUnknown")
    return "操作结果尚未确认。请刷新状态核实，不要重复提交。";
  return pluginOperationMessage(category);
}
