"use client";
import { isPluginNativeRuntime } from "plugin-client";
import { CatalogCard } from "@/features/plugins/components/catalog-card";
import { useOptionalPluginRuntime } from "./plugin-runtime-provider";
import { newRequestId } from "@/features/plugins/client";
import { toast } from "@/components/ui/toast";
import type { PluginViewV3 } from "@/features/plugins/view-types";
export function PluginItem({
  plugin,
  onSelect,
}: {
  readonly plugin: PluginViewV3;
  readonly onSelect: () => void;
}) {
  const runtime = useOptionalPluginRuntime();
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const perform = (kind: "install" | "uninstall") => {
    if (!runtime) return;
    if (kind === "uninstall" && "previewUninstall" in runtime.client) {
      onSelect();
      return;
    }
    void runtime
      .runQuickAction(plugin.packageId, async () => {
        const operation =
          kind === "install"
            ? await runtime.client.install(request())
            : await runtime.client.uninstall(request());
        await runtime.registerOperation(operation);
      })
      .catch(() =>
        toast.add({
          title:
            kind === "install"
              ? "安装请求未完成，请检查状态"
              : "卸载请求未完成，请检查状态",
          type: "error",
          timeout: 0,
        }),
      );
  };
  return (
    <CatalogCard
      entry={{ kind: plugin.catalogKind ?? "plugin", plugin }}
      operation={runtime?.operations[plugin.packageId] ?? null}
      busy={
        !isPluginNativeRuntime() ||
        !runtime ||
        !!runtime.quickActions[plugin.packageId]
      }
      onOpen={onSelect}
      onInstall={() => perform("install")}
      onUninstall={() => perform("uninstall")}
      onCancel={() => {
        const operation = runtime?.operations[plugin.packageId];
        if (operation)
          void runtime?.cancelOperation(operation.operationId).catch(() =>
            toast.add({
              title: "取消结果尚未确认，请检查状态",
              type: "error",
              timeout: 0,
            }),
          );
      }}
    />
  );
}
