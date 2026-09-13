import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

const labels: Record<string, string> = {
  installed: "已安装",
  notInstalled: "未安装",
  running: "运行中",
  stopped: "已停止",
  attached: "已连接 Agent",
  detached: "未连接 Agent",
  waitingAgent: "等待 Agent",
  compatible: "RFEM 兼容",
  notDetected: "未检测到 RFEM",
  unsupported: "RFEM 版本不受支持",
};

export function PluginStatus({ plugin }: { readonly plugin: PluginViewV1 }) {
  const statuses = [
    plugin.installationState,
    plugin.processState,
    plugin.attachmentState,
    plugin.softwareState,
  ];
  return (
    <dl className="grid gap-2 text-sm sm:grid-cols-2" aria-label="插件状态">
      {statuses.map((status, index) => (
        <div
          className="rounded-md border bg-muted/30 px-3 py-2"
          key={`${status}-${index}`}
        >
          <dt className="text-xs text-muted-foreground">
            {["安装", "进程", "Agent", "RFEM"][index]}
          </dt>
          <dd className="font-medium">{labels[status] ?? status}</dd>
        </div>
      ))}
    </dl>
  );
}
