"use client";

import { useEffect, useState } from "react";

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
import { PluginConfiguration } from "@/components/plugins/plugin-configuration";
import { PluginStatus } from "@/components/plugins/plugin-status";
import { PluginToolsView } from "@/components/plugins/plugin-tools";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  createPluginAgentClient,
  type PluginTools,
} from "@/lib/plugins/agent-client";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

export function PluginDetail({
  plugin,
  client,
  connection,
  nativeRuntime,
  onRefresh,
}: {
  readonly plugin: PluginViewV1;
  readonly client: PluginHostClient;
  readonly connection?: AgentServerConnection;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string>();
  const [forceStopAvailable, setForceStopAvailable] = useState(false);
  const [tools, setTools] = useState<PluginTools>();
  const connector = plugin.connectorInstanceId;

  useEffect(() => {
    if (!connection || !connector || plugin.attachmentState !== "attached") {
      return;
    }
    let active = true;
    void createPluginAgentClient(connection)
      .getTools(connector)
      .then((value) => active && setTools(value))
      .catch(() => active && setTools(undefined));
    return () => {
      active = false;
    };
  }, [connection, connector, plugin.attachmentState]);

  const action = async (run: () => Promise<unknown>, success: string) => {
    setBusy(true);
    setMessage(undefined);
    try {
      await run();
      setForceStopAvailable(false);
      setMessage(success);
      await onRefresh();
    } catch (caught) {
      const category =
        typeof caught === "object" && caught !== null && "category" in caught
          ? String((caught as { category: unknown }).category)
          : "unknown";
      setMessage(pluginOperationMessage(category));
      setForceStopAvailable(category === "pluginBusy");
    } finally {
      setBusy(false);
    }
  };
  const request = () => ({
    requestId: newRequestId(),
    connectorInstanceId: connector ?? "dlubal-rfem-default",
    expectedRevision: plugin.revision,
  });

  return (
    <article className="space-y-7 rounded-xl border bg-card p-6">
      <header>
        <p className="text-sm text-muted-foreground">OpenDesign 官方插件</p>
        <h2 className="text-2xl font-semibold">{plugin.displayName}</h2>
        <p className="text-sm text-muted-foreground">
          插件 {plugin.pluginVersion} · RFEM 6.14.0013.249 · dlubal.api 2.14.13
        </p>
      </header>
      {!nativeRuntime ? (
        <p className="rounded-md border border-dashed p-3 text-sm">
          请在桌面应用中使用安装、密钥与进程操作。
        </p>
      ) : null}
      <PluginStatus plugin={plugin} />
      <PluginConfiguration
        busy={busy || !nativeRuntime || !connector}
        onDelete={() =>
          action(() => client.deleteSecret(request()), "密钥已删除")
        }
        onSave={(value) =>
          action(() => client.setSecret({ ...request(), value }), "密钥已保存")
        }
        onValidate={() =>
          action(async () => {
            if (!connection || !connector)
              throw { category: "agentUnavailable" };
            await createPluginAgentClient(connection).getTools(connector);
          }, "Provider 连接验证通过")
        }
        plugin={plugin}
      />
      <PluginToolsView
        onPreference={(nativeName, enabled, approval) => {
          if (!connection || !connector || !tools) return;
          void action(async () => {
            await createPluginAgentClient(connection).setPreferences(
              connector,
              {
                expectedGeneration: tools.generation,
                expectedRevision: tools.revision,
                tools: tools.tools.map((tool) => ({
                  nativeToolName: tool.nativeToolName,
                  enabled:
                    tool.nativeToolName === nativeName ? enabled : tool.enabled,
                  approval:
                    tool.nativeToolName === nativeName
                      ? approval
                      : tool.approval,
                })),
              },
            );
            setTools(
              await createPluginAgentClient(connection).getTools(connector),
            );
          }, "工具偏好已更新");
        }}
        runtime={
          connection && connector && plugin.attachmentState === "attached"
            ? tools
            : undefined
        }
      />
      <section className="flex flex-wrap gap-2" aria-label="插件操作">
        {plugin.installationState === "notInstalled" ? (
          <Button
            disabled={
              busy || !nativeRuntime || plugin.detectedSoftware.length === 0
            }
            onClick={() =>
              void action(
                () =>
                  client.install({
                    requestId: newRequestId(),
                    packageId: plugin.packageId,
                    softwareIdentity:
                      plugin.detectedSoftware[0]?.safeIdentity ?? "",
                    expectedRevision: plugin.revision,
                  }),
                "安装已开始",
              )
            }
            type="button"
          >
            安装
          </Button>
        ) : plugin.processState === "running" ? (
          <>
            <Button
              disabled={busy || !connector}
              onClick={() =>
                void action(
                  () => client.stop({ ...request(), mode: "graceful" }),
                  "已停止",
                )
              }
            >
              停止
            </Button>
            {forceStopAvailable ? (
              <Button
                disabled={busy || !connector}
                onClick={() =>
                  void action(
                    () => client.stop({ ...request(), mode: "force" }),
                    "已强制停止；先前在途操作的结果可能未知",
                  )
                }
                variant="destructive"
              >
                强制停止
              </Button>
            ) : null}
          </>
        ) : (
          <Button
            disabled={busy || !connector || !plugin.credentialConfigured}
            onClick={() => void action(() => client.start(request()), "已启动")}
          >
            启动
          </Button>
        )}
        <Button
          disabled={
            busy ||
            !nativeRuntime ||
            !connector ||
            plugin.processState === "running"
          }
          onClick={() =>
            void action(() => client.reassignPort(request()), "端口已重新分配")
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
              !nativeRuntime ||
              !connector ||
              plugin.processState === "running"
            }
            render={<Button variant="outline" />}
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
      {message ? (
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {message}
        </p>
      ) : null}
    </article>
  );
}
