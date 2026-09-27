"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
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
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import type {
  PluginOperationV2,
  PluginViewV1,
} from "@/lib/plugins/generated/host-contract";

import { RfemCredentialPanel } from "./credential-panel";
import { PluginActions } from "@/components/plugins/plugins/plugin-actions";

type RfemDetail = Extract<PluginViewV1["detail"], { kind: "dlubalRfem" }>;
type RfemPlugin = Omit<PluginViewV1, "detail"> & { detail: RfemDetail };

function errorCategory(caught: unknown): string {
  return typeof caught === "object" && caught !== null && "category" in caught
    ? String((caught as { category: unknown }).category)
    : "unknown";
}

export function DlubalRfemDetail({
  plugin,
  client,
  connection,
  nativeRuntime,
  onRefresh,
  operation,
  onOperationStarted,
  onRunQuickAction,
  quickActionPending,
  actionsTarget,
}: {
  readonly plugin: RfemPlugin;
  readonly client: PluginHostClient;
  readonly connection?: AgentServerConnection;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
  readonly operation?: PluginOperationV2;
  readonly onOperationStarted?: (operation: PluginOperationV2) => void;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly quickActionPending?: boolean;
  readonly actionsTarget?: HTMLElement | null;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string>();
  const [forceStopAvailable, setForceStopAvailable] = useState(false);
  const connector = plugin.connectorInstanceId;
  const operationBusy =
    operation?.state === "queued" ||
    operation?.state === "running" ||
    quickActionPending;

  const request = () => ({
    requestId: newRequestId(),
    connectorInstanceId: connector ?? "dlubal-rfem-default",
    expectedRevision: plugin.revision,
  });

  const action = async (run: () => Promise<unknown>, success: string) => {
    setBusy(true);
    setMessage(undefined);
    try {
      await (onRunQuickAction ? onRunQuickAction("dlubal-rfem", run) : run());
      setForceStopAvailable(false);
      setMessage(success);
      await onRefresh();
    } catch (caught) {
      const category = errorCategory(caught);
      setMessage(pluginOperationMessage(category));
      setForceStopAvailable(category === "pluginBusy");
      if (category === "revisionConflict") await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  const identities = plugin.detail.detectedSoftware?.identities ?? [];
  const installable =
    identities.length === 1 && identities[0]?.compatibility === "compatible";

  return (
    <div className="space-y-6">
      {!nativeRuntime ? (
        <p className="rounded-md border border-dashed p-3 text-sm">
          请在桌面应用中使用 RFEM 安装、密钥与进程管理。
        </p>
      ) : null}
      <RfemCredentialPanel
        busy={busy || operationBusy || !nativeRuntime || !connector}
        detail={plugin.detail}
        onDelete={() =>
          action(() => client.deleteSecret(request()), "密钥已删除")
        }
        onSave={(value) =>
          action(() => client.setSecret({ ...request(), value }), "密钥已保存")
        }
        onValidate={() =>
          action(async () => {
            if (!connection || !connector) {
              throw { category: "agentUnavailable" };
            }
            const tools =
              await createPluginAgentClient(connection).getTools(plugin);
            if (!tools) throw { category: "attachmentRejected" };
          }, "Provider 连接验证通过")
        }
      />
      <PluginActions target={actionsTarget}>
        <section className="flex flex-wrap gap-2" aria-label="RFEM 插件操作">
          {plugin.detail.installationState === "notInstalled" ? (
            <Button
              disabled={busy || operationBusy || !nativeRuntime || !installable}
              onClick={() => {
                const identity = identities[0];
                if (!identity) return;
                void action(async () => {
                  const operation = await client.install({
                    requestId: newRequestId(),
                    packageId: "dlubal-rfem",
                    softwareIdentity: identity.safeIdentity,
                    expectedRevision: plugin.revision,
                  });
                  onOperationStarted?.(operation);
                }, "安装已开始");
              }}
              type="button"
            >
              安装
            </Button>
          ) : plugin.detail.processState === "running" ? (
            <>
              <Button
                disabled={busy || operationBusy || !connector}
                onClick={() =>
                  void action(
                    () => client.stop({ ...request(), mode: "graceful" }),
                    "已停止",
                  )
                }
                type="button"
              >
                停止
              </Button>
              {forceStopAvailable ? (
                <Button
                  disabled={busy || operationBusy || !connector}
                  onClick={() =>
                    void action(
                      () => client.stop({ ...request(), mode: "force" }),
                      "已强制停止；先前在途操作的结果可能未知",
                    )
                  }
                  type="button"
                  variant="destructive"
                >
                  强制停止
                </Button>
              ) : null}
            </>
          ) : (
            <Button
              disabled={
                busy ||
                operationBusy ||
                !connector ||
                !plugin.detail.credentialConfigured
              }
              onClick={() =>
                void action(() => client.start(request()), "已启动")
              }
              type="button"
            >
              启动
            </Button>
          )}
          <Button
            disabled={
              busy ||
              operationBusy ||
              !nativeRuntime ||
              !connector ||
              plugin.detail.processState === "running"
            }
            onClick={() =>
              void action(
                () => client.reassignPort(request()),
                "端口已重新分配",
              )
            }
            type="button"
            variant="outline"
          >
            重新分配端口
          </Button>
          <AlertDialog>
            <AlertDialogTrigger
              disabled={
                busy ||
                operationBusy ||
                !nativeRuntime ||
                !connector ||
                plugin.detail.processState === "running"
              }
              render={<Button type="button" variant="outline" />}
            >
              卸载
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>卸载 Dlubal RFEM 插件？</AlertDialogTitle>
                <AlertDialogDescription>
                  默认保留已手动保存的配置，重新安装后可以继续使用。也可以同时删除配置和密钥。
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter className="sm:flex-wrap">
                <AlertDialogCancel>取消</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() =>
                    void action(
                      () =>
                        client.uninstall({
                          ...request(),
                          deleteConfiguration: false,
                        }),
                      "插件已卸载，配置已保留",
                    )
                  }
                  variant="outline"
                >
                  卸载并保留配置
                </AlertDialogAction>
                <AlertDialogAction
                  onClick={() =>
                    void action(
                      () =>
                        client.uninstall({
                          ...request(),
                          deleteConfiguration: true,
                        }),
                      "插件和配置已删除",
                    )
                  }
                  variant="destructive"
                >
                  卸载并删除配置
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </section>
      </PluginActions>
      {message ? (
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {message}
        </p>
      ) : null}
    </div>
  );
}
