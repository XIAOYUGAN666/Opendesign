"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import type { PluginOperationV2 } from "@/lib/plugins/generated/host-contract";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import {
  getRhinoUiState,
  RhinoConnectionPanel,
  type RhinoPluginView,
} from "./connection-panel";
import { PluginActions } from "@/components/plugins/plugins/plugin-actions";

export type RhinoFixtureActions = {
  readonly registerBridge: () => void;
  readonly disconnect: () => void;
  readonly requireRepair: () => void;
};

function errorCategory(caught: unknown): string {
  return typeof caught === "object" && caught !== null && "category" in caught
    ? String((caught as { category: unknown }).category)
    : "unknown";
}

export function RhinoDetail({
  plugin,
  client,
  nativeRuntime,
  onRefresh,
  fixtureActions,
  operation,
  onOperationStarted,
  onRunQuickAction,
  quickActionPending,
  actionsTarget,
}: {
  readonly plugin: RhinoPluginView;
  readonly client: PluginHostClient;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
  readonly fixtureActions?: RhinoFixtureActions;
  readonly operation?: PluginOperationV2;
  readonly onOperationStarted?: (operation: PluginOperationV2) => void;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly quickActionPending?: boolean;
  readonly actionsTarget?: HTMLElement | null;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string>();
  const state = getRhinoUiState(plugin);
  const connector = plugin.connectorInstanceId;
  const operationBusy =
    operation?.state === "queued" ||
    operation?.state === "running" ||
    quickActionPending;

  const action = async (run: () => Promise<unknown>, success?: string) => {
    setBusy(true);
    setMessage(undefined);
    try {
      await (onRunQuickAction ? onRunQuickAction("rhino", run) : run());
      setMessage(success);
      await onRefresh();
    } catch (caught) {
      const category = errorCategory(caught);
      setMessage(pluginOperationMessage(category));
      if (category === "revisionConflict") await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const install = () =>
    action(async () => {
      const operation = await client.install({
        packageId: "rhino",
        requestId: newRequestId(),
        expectedRevision: plugin.revision,
      });
      onOperationStarted?.(operation);
    });

  const retryLabel = state === "repairRequired" ? "重试修复" : "重试连接";
  const runFixtureAction = (run: () => void, success: string) => {
    run();
    void onRefresh().then(() => setMessage(success));
  };

  return (
    <div className="space-y-4">
      {!nativeRuntime ? (
        <p className="rounded-md border border-dashed p-3 text-sm">
          请在桌面应用中管理 Rhino 内插件的安装与连接。
        </p>
      ) : null}
      <RhinoConnectionPanel plugin={plugin} />
      <PluginActions target={actionsTarget}>
        <section aria-label="Rhino 内插件管理">
          <div className="flex flex-wrap gap-2">
            {state === "notInstalled" ? (
              <Button
                disabled={busy || operationBusy || !nativeRuntime}
                onClick={() => void install()}
                type="button"
              >
                安装 Rhino 内插件
              </Button>
            ) : (
              <>
                <Button
                  disabled={busy || operationBusy || !nativeRuntime}
                  onClick={() => void install()}
                  type="button"
                  variant="outline"
                >
                  更新 Rhino 内插件
                </Button>
                <Button
                  disabled={busy || operationBusy || !nativeRuntime}
                  onClick={() =>
                    void action(
                      () =>
                        client.retry({
                          packageId: "rhino",
                          requestId: newRequestId(),
                          expectedRevision: plugin.revision,
                        }),
                      "已提交 Rhino 连接重试",
                    )
                  }
                  type="button"
                  variant="outline"
                >
                  {retryLabel}
                </Button>
              </>
            )}
            <Button
              disabled={busy || operationBusy || !nativeRuntime}
              onClick={() =>
                void action(() => client.refresh("rhino"), "Rhino 状态已刷新")
              }
              type="button"
              variant="outline"
            >
              刷新 Rhino 状态
            </Button>
            {state !== "notInstalled" ? (
              <AlertDialog>
                <AlertDialogTrigger
                  disabled={operationBusy || !nativeRuntime || !connector}
                  render={<Button type="button" variant="destructive" />}
                >
                  卸载
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>卸载 Rhino 内插件？</AlertDialogTitle>
                    <AlertDialogDescription>
                      将卸载受管理的 Rhino
                      内插件并保留本地配置。此操作不会启动或关闭 Rhino。
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>取消</AlertDialogCancel>
                    <AlertDialogAction
                      onClick={() =>
                        void action(
                          () =>
                            client.uninstall({
                              connectorInstanceId: connector ?? "",
                              expectedRevision: plugin.revision,
                              requestId: newRequestId(),
                              deleteConfiguration: false,
                            }),
                          "Rhino 内插件已卸载；本地配置已保留",
                        )
                      }
                      variant="destructive"
                    >
                      卸载并保留配置
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            ) : null}
          </div>
        </section>
      </PluginActions>
      {fixtureActions ? (
        <section
          aria-label="确定性测试夹具"
          className="flex flex-wrap gap-2 rounded-md border border-dashed p-3"
        >
          <Button
            disabled={busy || operationBusy}
            onClick={() =>
              runFixtureAction(
                fixtureActions.registerBridge,
                "测试夹具已模拟 Bridge 注册",
              )
            }
            type="button"
            variant="outline"
          >
            模拟 Bridge 注册（仅 E2E）
          </Button>
          <Button
            disabled={busy || operationBusy}
            onClick={() =>
              runFixtureAction(
                fixtureActions.disconnect,
                "测试夹具已模拟 Rhino 断开",
              )
            }
            type="button"
            variant="outline"
          >
            模拟 Rhino 断开（仅 E2E）
          </Button>
          <Button
            disabled={busy || operationBusy}
            onClick={() =>
              runFixtureAction(
                fixtureActions.requireRepair,
                "测试夹具已模拟安装冲突",
              )
            }
            type="button"
            variant="outline"
          >
            模拟安装冲突（仅 E2E）
          </Button>
        </section>
      ) : null}
      {message ? (
        <p
          aria-live="polite"
          className="text-sm text-muted-foreground"
          role="status"
        >
          {message}
        </p>
      ) : null}
    </div>
  );
}
