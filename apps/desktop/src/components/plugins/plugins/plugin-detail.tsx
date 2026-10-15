"use client";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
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
import { PluginStatus } from "./plugin-status";
import { PluginActions } from "./plugin-actions";
import { PluginOperationProgress } from "./plugin-operation-progress";
import { PluginToolsPanel } from "./plugin-tools-panel";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  createPluginAgentClient,
  type PluginTools,
  type ToolPreferences,
} from "@/lib/plugins/agent-client";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import type { components } from "@/lib/plugins/generated/agent-contract";
import type {
  PluginViewV2,
  PluginOperationV3,
} from "@/lib/plugins/generated/host-contract.v3";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";

type Snapshot = { tools: PluginTools; preferences: ToolPreferences };
export function PluginDetail({
  plugin,
  client,
  connection,
  nativeRuntime,
  onRefresh,
  operation,
  onOperationStarted,
  onCancelOperation,
  onRunQuickAction,
  quickActionPending,
  insideDialog = false,
  actionsTarget,
}: {
  readonly plugin: PluginViewV2;
  readonly client: PluginHostClient;
  readonly connection?: AgentServerConnection;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
  readonly operation?: PluginOperationV3;
  readonly onOperationStarted?: (operation: PluginOperationV3) => void;
  readonly onCancelOperation?: (id: string) => Promise<unknown>;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly quickActionPending?: boolean;
  readonly insideDialog?: boolean;
  readonly actionsTarget?: HTMLDivElement | null;
}) {
  const identity = `${plugin.packageId}\0${plugin.revision}\0${connection?.agentServerUrl}\0${connection?.uiAccessToken}`;
  const currentIdentity = useRef(identity);
  useLayoutEffect(() => {
    currentIdentity.current = identity;
    return () => {
      currentIdentity.current = "";
    };
  }, [identity]);
  const [snapshot, setSnapshot] = useState<{ key: string; value: Snapshot }>();
  const [pending, setPending] = useState<{ key: string; token: symbol }>();
  const [notice, setNotice] = useState<{ key: string; message: string }>();
  const current = snapshot?.key === identity ? snapshot.value : undefined;
  const busy =
    pending?.key === identity ||
    quickActionPending ||
    operation?.state === "queued" ||
    operation?.state === "running";
  const showError = useCallback(
    (error: unknown) => {
      const category =
        typeof error === "object" && error !== null && "category" in error
          ? String(error.category)
          : "resultUnknown";
      if (currentIdentity.current === identity)
        setNotice({ key: identity, message: pluginOperationMessage(category) });
    },
    [identity],
  );
  useEffect(() => {
    if (!connection) return;
    let active = true;
    const agent = createPluginAgentClient(connection);
    void Promise.all([
      agent.tools(plugin.packageId),
      agent.preferences(plugin.packageId),
    ])
      .then(([tools, preferences]) => {
        if (active)
          setSnapshot({ key: identity, value: { tools, preferences } });
      })
      .catch((error) => {
        if (active) showError(error);
      });
    return () => {
      active = false;
    };
  }, [connection, identity, plugin.packageId, showError]);
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const run = async (action: () => Promise<unknown>) => {
    if (busy) return;
    const token = Symbol();
    setPending({ key: identity, token });
    setNotice(undefined);
    try {
      await (onRunQuickAction
        ? onRunQuickAction(plugin.packageId, action)
        : action());
      if (currentIdentity.current === identity) await onRefresh();
    } catch (error) {
      showError(error);
    } finally {
      setPending((value) => (value?.token === token ? undefined : value));
    }
  };
  const permission = async (
    change: components["schemas"]["ToolPreferenceV2"],
  ) => {
    if (!connection || !current || busy) return;
    const token = Symbol();
    setPending({ key: identity, token });
    const agent = createPluginAgentClient(connection);
    try {
      const tools = current.tools.tools
        .map(
          (tool) =>
            current.preferences.tools.find(
              (item) =>
                item.nativeToolName === tool.name &&
                item.semanticFingerprint === tool.semanticFingerprint,
            ) ?? {
              nativeToolName: tool.name,
              semanticFingerprint: tool.semanticFingerprint,
              permission: "ask" as const,
            },
        )
        .map((item) =>
          item.nativeToolName === change.nativeToolName ? change : item,
        );
      await agent.updatePreferences(plugin.packageId, {
        identity: current.tools.identity,
        expectedRevision: current.preferences.revision,
        tools,
      });
    } catch (error) {
      showError(error);
    } finally {
      try {
        const preferences = await agent.preferences(plugin.packageId);
        if (currentIdentity.current === identity)
          setSnapshot({ key: identity, value: { ...current, preferences } });
      } catch (error) {
        showError(error);
      }
      setPending((value) => (value?.token === token ? undefined : value));
    }
  };
  const register = (value: PluginOperationV3) => {
    if (currentIdentity.current === identity) onOperationStarted?.(value);
  };
  const installed = plugin.installationState !== "notInstalled";
  return (
    <article
      className={
        insideDialog
          ? "grid min-h-0 flex-1 overflow-y-auto lg:grid-cols-[minmax(16rem,28%)_minmax(0,1fr)] lg:overflow-hidden"
          : "grid gap-6 rounded-xl border bg-card p-6 lg:grid-cols-[minmax(16rem,28%)_minmax(0,1fr)]"
      }
    >
      <section
        aria-label="概览"
        className={
          insideDialog
            ? "space-y-5 border-b p-6 lg:min-h-0 lg:overflow-y-auto lg:border-r lg:border-b-0"
            : "space-y-5"
        }
      >
        {!insideDialog ? (
          <header>
            <h2 className="text-2xl font-semibold">{plugin.displayName}</h2>
            <p className="text-sm text-muted-foreground">
              插件版本 {plugin.pluginVersion ?? "尚未安装"}
            </p>
          </header>
        ) : null}
        <h3 className="font-medium">概览</h3>
        <p className="text-sm text-muted-foreground">
          {plugin.description ?? plugin.presentation.description}
        </p>
        <PluginStatus plugin={plugin} />
        <PluginOperationProgress
          operation={operation}
          onCancel={onCancelOperation}
        />
        <PluginActions target={actionsTarget}>
          <div className="flex flex-wrap gap-2">
            {!installed ? (
              <Button
                disabled={!nativeRuntime || busy}
                onClick={() =>
                  void run(async () => {
                    register(await client.install(request()));
                  })
                }
              >
                安装
              </Button>
            ) : (
              <>
                <Button
                  disabled={!nativeRuntime || busy}
                  onClick={() =>
                    void run(() =>
                      client.setEnabled({
                        ...request(),
                        enabled: !plugin.enabled,
                      }),
                    )
                  }
                >
                  {plugin.enabled ? "禁用" : "启用"}
                </Button>
                <Button
                  variant="outline"
                  disabled={!nativeRuntime || busy}
                  onClick={() =>
                    void run(async () => {
                      register(await client.update(request()));
                    })
                  }
                >
                  更新
                </Button>
                <AlertDialog key={identity}>
                  <AlertDialogTrigger
                    render={
                      <Button
                        variant="outline"
                        disabled={!nativeRuntime || busy}
                      />
                    }
                  >
                    卸载
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>
                        卸载 {plugin.displayName}？
                      </AlertDialogTitle>
                      <AlertDialogDescription>
                        卸载插件会移除已安装的插件，配置保留。正在使用的资源须先由运行任务释放。
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>取消</AlertDialogCancel>
                      <AlertDialogAction
                        disabled={!nativeRuntime || busy}
                        onClick={() =>
                          void run(async () => {
                            register(await client.uninstall(request()));
                          })
                        }
                      >
                        确认卸载
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </>
            )}
          </div>
        </PluginActions>
        {notice?.key === identity ? (
          <p role="status" className="text-sm text-muted-foreground">
            {notice.message}
          </p>
        ) : null}
      </section>
      <div
        className={
          insideDialog ? "min-w-0 p-6 lg:min-h-0 lg:overflow-y-auto" : "min-w-0"
        }
      >
        <PluginToolsPanel
          runtime={current?.tools}
          preferences={current?.preferences}
          busy={busy}
          onPreference={(change) => void permission(change)}
        />
      </div>
    </article>
  );
}
