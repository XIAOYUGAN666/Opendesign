import type { PluginError } from "@/lib/plugins/generated/host-contract";

/**
 * User-facing guidance for every category the Host can return from a plugin operation.
 *
 * The category stays the IPC contract; this map only turns it into an actionable sentence. Every
 * `PluginError` member must be present so that a new Host category cannot silently degrade into a
 * bare code in the UI.
 */
export const pluginOperationGuidance: Record<PluginError, string> = {
  revisionConflict: "插件状态已变化，请刷新后重试。",
  missingSecret: "请先保存 Dlubal API 密钥。",
  secretStoreUnavailable: "Windows 凭据管理器当前不可用。",
  secretStateUnknown: "无法确认凭据状态，请重试。",
  invalidContract: "请求与当前 Host 契约不一致，请更新应用后重试。",
  untrustedRelease: "发布者签名校验失败，请确认发行目录来自官方渠道。",
  releaseExpired: "该发布已过期，请等待新的签名发布。",
  releaseRevoked: "该发布已被撤销。",
  downgradeRejected: "该发布低于已安装版本，已拒绝降级。",
  artifactMismatch: "收到的安装包与签名目录不一致，已丢弃。",
  unsafeArchive: "安装包结构不安全，已拒绝解压。",
  tampered: "已安装内容与发布记录不一致。",
  storageUnavailable: "无法写入插件数据目录，请检查磁盘空间与权限。",
  downloadFailed:
    "无法连接 GitHub 下载安装包。请确认本机网络或代理可访问 github.com 与 release-assets.githubusercontent.com，然后重试。",
  downloadRejected:
    "下载来源返回了非预期响应，请稍后重试；若持续出现，请检查网络代理是否中断了下载。",
  operationCancelled: "操作已取消。",
  hostAlreadyRunning: "已有另一个 Provider 实例在运行。",
  providerStartFailed: "Provider 启动失败，请查看插件诊断。",
  providerExited: "Provider 进程已退出，请重新启动。",
  portInUse: "首选端口被占用，可点击“重新分配端口”。",
  pluginBusy: "插件仍有在途操作，请稍后重试或强制停止。",
  agentUnavailable: "Agent Server 未连接，请先启动 Agent。",
  attachmentRejected: "Agent 拒绝挂载该连接器。",
  catalogUnavailable: "当前环境没有可用的签名发布。",
};

export function pluginOperationMessage(category: string): string {
  const guidance =
    pluginOperationGuidance[category as PluginError] ?? "请重试或查看插件诊断。";
  return `操作未完成：${guidance}`;
}
