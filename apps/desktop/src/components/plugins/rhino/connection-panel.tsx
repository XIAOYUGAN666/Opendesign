import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";
import {
  pluginLifecycleMessage,
  pluginOperationMessage,
} from "@/lib/plugins/plugin-error-guidance";

type RhinoDetail = Extract<PluginViewV1["detail"], { kind: "rhino" }>;
export type RhinoPluginView = Omit<PluginViewV1, "detail"> & {
  detail: RhinoDetail;
};

export type RhinoUiState =
  | "notInstalled"
  | "activationPending"
  | "waitingForRhino"
  | "connecting"
  | "ready"
  | "repairRequired";

export function getRhinoUiState(plugin: RhinoPluginView): RhinoUiState {
  const { detail } = plugin;
  if (detail.installationState === "notInstalled") return "notInstalled";
  if (detail.installationState === "activationPending") {
    return "activationPending";
  }
  if (detail.installationState === "repairRequired") return "repairRequired";
  if (
    detail.connectionState === "error" ||
    detail.attachmentState === "error"
  ) {
    return "repairRequired";
  }
  if (
    detail.ready &&
    detail.connectionState === "connected" &&
    detail.attachmentState === "attached"
  ) {
    return "ready";
  }
  if (
    detail.connectionState === "connecting" ||
    detail.connectionState === "reconnecting"
  ) {
    return "connecting";
  }
  return "waitingForRhino";
}

const stateLabels: Record<RhinoUiState, string> = {
  notInstalled: "未安装",
  activationPending: "等待 Rhino 重新加载",
  waitingForRhino: "等待 Rhino 运行",
  connecting: "正在连接 Rhino",
  ready: "已连接 Rhino",
  repairRequired: "需要修复",
};

function lifecycleText(state: RhinoUiState): string {
  switch (state) {
    case "activationPending":
    case "waitingForRhino":
    case "repairRequired":
      return pluginLifecycleMessage(state);
    case "notInstalled":
      return "Rhino 内插件尚未安装。安装后由 Rhino 在后续启动时加载。";
    case "connecting":
      return "正在验证 Rhino 内插件连接；此过程不会启动 Rhino。";
    case "ready":
      return "Rhino 已连接；实际工具由 Agent 从当前连接器发现。";
  }
}

export function RhinoConnectionPanel({
  plugin,
}: {
  readonly plugin: RhinoPluginView;
}) {
  const state = getRhinoUiState(plugin);
  const detail = plugin.detail;
  const connectionLabel = stateLabels[state];
  const message = plugin.error
    ? pluginOperationMessage(plugin.error)
    : lifecycleText(state);

  return (
    <section
      aria-label="Rhino 连接状态"
      className="space-y-3 rounded-lg border p-4"
    >
      <div className="grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <p className="text-xs text-muted-foreground">内插件安装状态</p>
          <p className="font-medium">{stateLabels[state]}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Rhino 连接</p>
          <p className="font-medium">{connectionLabel}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Agent 连接器</p>
          <p className="font-medium">
            {detail.attachmentState === "attached"
              ? "已附加"
              : detail.attachmentState === "discovering"
                ? "正在发现"
                : detail.attachmentState === "error"
                  ? "需要检查"
                  : "未附加"}
          </p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">内插件版本</p>
          <p className="font-medium">
            {detail.nativePackageVersion ?? "未安装"}
          </p>
        </div>
      </div>
      <p
        aria-live="polite"
        className="text-sm text-muted-foreground"
        role="status"
      >
        {message}
      </p>
    </section>
  );
}
