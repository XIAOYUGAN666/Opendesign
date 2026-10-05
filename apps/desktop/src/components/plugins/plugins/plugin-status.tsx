import type {
  PluginAttachmentStateV1,
  PluginInstallationStateV1,
  PluginProcessStateV1,
  PluginSoftwareStateV1,
  PluginViewV1,
} from "@/lib/plugins/generated/host-contract";

const installationLabels: Record<PluginInstallationStateV1, string> = {
  installed: "已安装",
  notInstalled: "未安装",
  activationPending: "等待 Rhino 重新加载",
  repairRequired: "需要修复",
};

const processLabels: Record<PluginProcessStateV1, string> = {
  running: "运行中",
  stopped: "已停止",
  starting: "正在启动",
  stopping: "正在停止",
  failed: "运行失败",
};

const attachmentLabels: Record<PluginAttachmentStateV1, string> = {
  attached: "已连接 Agent",
  detached: "未连接 Agent",
  discovering: "正在发现连接器",
  error: "连接器状态异常",
};

const softwareLabels: Record<PluginSoftwareStateV1, string> = {
  compatible: "版本兼容",
  notDetected: "未检测到软件",
  unsupported: "软件版本不受支持",
};

const connectionLabels = {
  waitingForRhino: "等待 Rhino 运行",
  connecting: "正在连接 Rhino",
  connected: "已连接 Rhino",
  reconnecting: "正在重新连接 Rhino",
  error: "连接需要检查",
} as const;

export function PluginStatus({ plugin }: { readonly plugin: PluginViewV1 }) {
  const statuses =
    plugin.detail.kind === "dlubalRfem"
      ? [
          ["安装", installationLabels[plugin.detail.installationState]],
          ["进程", processLabels[plugin.detail.processState]],
          ["Agent", attachmentLabels[plugin.detail.attachmentState]],
          ["RFEM", softwareLabels[plugin.detail.softwareState]],
        ]
      : [
          ["内插件", installationLabels[plugin.detail.installationState]],
          ["Rhino 连接", connectionLabels[plugin.detail.connectionState]],
          ["Agent", attachmentLabels[plugin.detail.attachmentState]],
          ["Rhino", softwareLabels[plugin.detail.softwareState]],
        ];
  return (
    <dl className="grid gap-2 text-sm sm:grid-cols-2" aria-label="插件状态">
      {statuses.map(([label, status]) => (
        <div className="rounded-md border bg-muted/30 px-3 py-2" key={label}>
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="font-medium">{status}</dd>
        </div>
      ))}
    </dl>
  );
}
