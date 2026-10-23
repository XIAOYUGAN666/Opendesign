"use client";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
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
import { PluginStatus, pluginDetailErrorMessage } from "./plugin-status";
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
import type { InitialConfigurationIntent } from "./plugin-detail-dialog";
import { PluginConfigurationPanel } from "./plugin-configuration-panel";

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
  onRetryUninstall,
  onRunQuickAction,
  quickActionPending,
  insideDialog = false,
  actionsTarget,
  interactive = true,
  onInitialConfigurationIntent,
  onInteractivityChange,
  onOpenThread,
  configurationIntent = null,
  onConfigurationIntentConsumed,
}: {
  readonly plugin: PluginViewV2;
  readonly client: PluginHostClient;
  readonly connection?: AgentServerConnection;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
  readonly operation?: PluginOperationV3;
  readonly onOperationStarted?: (operation: PluginOperationV3) => void;
  readonly onCancelOperation?: (id: string) => Promise<unknown>;
  readonly onRetryUninstall?: (id: string) => Promise<unknown>;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly quickActionPending?: boolean;
  readonly insideDialog?: boolean;
  readonly actionsTarget?: HTMLDivElement | null;
  readonly interactive?: boolean;
  readonly onInitialConfigurationIntent?: (
    intent: InitialConfigurationIntent,
  ) => void;
  readonly onInteractivityChange?: (interactive: boolean) => void;
  readonly onOpenThread?: (threadId: string) => Promise<void> | void;
  readonly configurationIntent?: InitialConfigurationIntent | null;
  readonly onConfigurationIntentConsumed?: () => void;
}) {
  const installAttempt = useRef<{
    packageId: string;
    requestId: string;
    operationId?: string;
    checked?: boolean;
  } | null>(null);
  const promptedInstallOperations = useRef(new Set<string>());
  const promptScope = `${plugin.packageId}\0${connection?.agentServerUrl}\0${connection?.uiAccessToken}\0${connection?.assistantId}`;
  useLayoutEffect(() => {
    if (!interactive) installAttempt.current = null;
    return () => {
      installAttempt.current = null;
    };
  }, [promptScope, interactive]);
  const inspectInstall = useCallback(
    async (value: PluginOperationV3) => {
      const attempt = installAttempt.current;
      if (
        !interactive ||
        !attempt ||
        attempt.checked ||
        value.kind !== "install" ||
        value.state !== "succeeded" ||
        value.packageId !== attempt.packageId ||
        value.operationId !== attempt.operationId ||
        promptedInstallOperations.current.has(
          `${promptScope}\0${value.operationId}`,
        )
      )
        return;
      attempt.checked = true;
      try {
        const view = await client.get(attempt.packageId);
        if (
          installAttempt.current !== attempt ||
          view.packageId !== attempt.packageId ||
          view.operationId !== value.operationId ||
          view.installationState === "notInstalled" ||
          view.installationState === "repairRequired"
        )
          return;
        if (
          view.connectionSettings.secretSlots.some(
            (slot) => slot.requiredForEngineering && !slot.configured,
          )
        ) {
          promptedInstallOperations.current.add(
            `${promptScope}\0${value.operationId}`,
          );
          onInitialConfigurationIntent?.({
            packageId: attempt.packageId,
            installOperationId: value.operationId,
            requestId: attempt.requestId,
          });
        }
      } catch {
        /* A missing owner readback never requests configuration. */
      }
    },
    [client, interactive, onInitialConfigurationIntent, promptScope],
  );
  useEffect(() => {
    if (operation) void inspectInstall(operation);
  });
  const identity = `${plugin.packageId}\0${plugin.revision}\0${connection?.agentServerUrl}\0${connection?.uiAccessToken}\0${connection?.assistantId}`;
  const currentIdentity = useRef(identity);
  useLayoutEffect(() => {
    currentIdentity.current = identity;
    return () => {
      currentIdentity.current = "";
    };
  }, [identity]);
  const [snapshot, setSnapshot] = useState<{ key: string; value: Snapshot }>();
  const [pending, setPending] = useState<{ key: string; token: symbol }>();
  const [configurationPending, setConfigurationPending] = useState<{
    key: string;
    client: PluginHostClient;
    value: boolean;
  }>();
  const [notice, setNotice] = useState<{
    key: string;
    message: string;
    threadIds?: readonly string[];
    source?: "metadata";
  }>();
  const noticeToken = useRef<symbol | null>(null);
  const current = snapshot?.key === identity ? snapshot.value : undefined;
  const removalFailed =
    operation?.kind === "uninstall" && operation.state === "failed";
  const installationIncomplete =
    operation?.packageId === plugin.packageId &&
    operation?.operationId === plugin.operationId &&
    (operation?.kind === "install" || operation?.kind === "update") &&
    operation.state === "failed" &&
    (operation.stage === "activating" || operation.stage === "reconciling");
  const busy =
    pending?.key === identity ||
    (configurationPending?.key === promptScope &&
      configurationPending.client === client &&
      configurationPending.value) ||
    quickActionPending ||
    operation?.state === "queued" ||
    operation?.state === "running";
  const showError = useCallback(
    (error: unknown, source?: "metadata") => {
      if (currentIdentity.current !== identity) return;
      const token = Symbol();
      noticeToken.current = token;
      const category =
        typeof error === "object" && error !== null && "category" in error
          ? String(error.category)
          : "resultUnknown";
      setNotice({
        key: identity,
        message: pluginDetailErrorMessage(category),
        source,
      });
      if (category === "pluginBusy" && source !== "metadata") {
        const read = connection
          ? createPluginAgentClient(connection).tools(plugin.packageId)
          : Promise.reject();
        void read
          .then((tools) => {
            if (
              currentIdentity.current !== identity ||
              noticeToken.current !== token
            )
              return;
            setNotice({
              key: identity,
              message: pluginDetailErrorMessage(category),
              threadIds: tools.activeThreadIds,
            });
          })
          .catch(() => {
            if (
              currentIdentity.current !== identity ||
              noticeToken.current !== token
            )
              return;
            setNotice({
              key: identity,
              message: `${pluginDetailErrorMessage(category)} 当前无法定位占用会话。`,
              threadIds: [],
            });
          });
      }
    },
    [identity, connection, plugin.packageId],
  );
  useEffect(() => {
    if (plugin.error === "pluginBusy" || operation?.error === "pluginBusy")
      showError({ category: "pluginBusy" });
  }, [
    plugin.error,
    operation?.operationId,
    operation?.revision,
    operation?.error,
    showError,
  ]);
  useEffect(() => {
    // Host CAS does not version Agent inventory. A fresh Host readback may
    // precede publication ACK; retry failed metadata on the operation's final
    // state/readback, without a timer or replaying an install/action.
    if (!connection || plugin.installationState === "notInstalled" || current)
      return;
    let active = true;
    const agent = createPluginAgentClient(connection);
    void Promise.all([
      agent.tools(plugin.packageId),
      agent.preferences(plugin.packageId),
    ])
      .then(([tools, preferences]) => {
        if (active) {
          setSnapshot({ key: identity, value: { tools, preferences } });
          setNotice((previous) =>
            previous?.key === identity && previous.source === "metadata"
              ? undefined
              : previous,
          );
        }
      })
      .catch((error) => {
        if (active) showError(error, "metadata");
      });
    return () => {
      active = false;
    };
  }, [
    connection,
    current,
    identity,
    plugin,
    operation?.operationId,
    operation?.state,
    showError,
  ]);
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const run = async (action: () => Promise<unknown>) => {
    if (busy) return;
    const token = Symbol();
    setPending({ key: identity, token });
    noticeToken.current = null;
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
              插件版本{" "}
              {plugin.pluginVersion ??
                plugin.presentation.version ??
                "尚未安装"}
            </p>
          </header>
        ) : null}
        <h3 className="font-medium">概览</h3>
        <p className="text-xs text-muted-foreground">
          {plugin.presentation.category}
          {plugin.presentation.author ? ` · ${plugin.presentation.author}` : ""}
        </p>
        <p className="text-sm text-muted-foreground">
          {plugin.description ?? plugin.presentation.description}
        </p>
        <PluginStatus plugin={plugin} />
        {installed ? (
          <PluginConfigurationPanel
            plugin={plugin}
            client={client}
            initialIntent={configurationIntent}
            onInitialIntentConsumed={() => onConfigurationIntentConsumed?.()}
            nativeRuntime={nativeRuntime}
            busy={!!busy || removalFailed}
            onRefresh={onRefresh}
            onRunQuickAction={onRunQuickAction}
            onPendingChange={(value) =>
              setConfigurationPending({ key: promptScope, client, value })
            }
          />
        ) : null}
        {!plugin.enabled && current?.tools.activeThreadIds.length ? (
          <p role="status" className="text-sm text-muted-foreground">
            已关闭，现有任务仍在使用。关闭仅影响新任务。
          </p>
        ) : null}
        <PluginOperationProgress
          operation={operation}
          onCancel={onCancelOperation}
          onRetry={
            onRetryUninstall
              ? (id) => run(() => onRetryUninstall(id))
              : undefined
          }
          retryDisabled={!nativeRuntime || !!busy}
        />
        <PluginActions target={actionsTarget}>
          <div className="flex flex-wrap gap-2">
            {!installed ? (
              <Button
                disabled={!nativeRuntime || busy || removalFailed}
                onClick={() =>
                  void run(async () => {
                    const intent = request();
                    const attempt = {
                      packageId: intent.packageId,
                      requestId: intent.requestId,
                      operationId: undefined as string | undefined,
                    };
                    installAttempt.current = attempt;
                    const result = await client.install(intent);
                    if (installAttempt.current !== attempt) return;
                    attempt.operationId = result.operationId;
                    register(result);
                    await inspectInstall(result);
                  })
                }
              >
                安装
              </Button>
            ) : (
              <>
                <Label>
                  启用插件
                  <Switch
                    checked={plugin.enabled}
                    disabled={!nativeRuntime || busy || removalFailed}
                    onCheckedChange={() =>
                      void run(() =>
                        client.setEnabled({
                          ...request(),
                          enabled: !plugin.enabled,
                        }),
                      )
                    }
                  />
                </Label>
                {!removalFailed &&
                (plugin.installationState === "repairRequired" ||
                  plugin.installationState === "activationPending" ||
                  installationIncomplete) ? (
                  <Button
                    variant="outline"
                    disabled={!nativeRuntime || busy || removalFailed}
                    onClick={() => void run(() => client.retry(request()))}
                  >
                    {installationIncomplete
                      ? operation.kind === "update"
                        ? "继续本次更新"
                        : "继续本次安装"
                      : "重试激活"}
                  </Button>
                ) : null}
                <Button
                  variant="outline"
                  disabled={!nativeRuntime || busy || removalFailed}
                  onClick={() =>
                    void run(async () => {
                      register(await client.update(request()));
                    })
                  }
                >
                  更新
                </Button>
                <AlertDialog
                  key={identity}
                  onOpenChange={(open) => {
                    if (open) installAttempt.current = null;
                    onInteractivityChange?.(!open);
                  }}
                >
                  <AlertDialogTrigger
                    render={
                      <Button
                        variant="outline"
                        disabled={!nativeRuntime || busy || removalFailed}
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
                        disabled={!nativeRuntime || busy || removalFailed}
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
          <div
            role="status"
            className="flex flex-col gap-2 text-sm text-muted-foreground"
          >
            {notice.message}
            {notice.threadIds?.length === 0 &&
            !notice.message.includes("无法定位") ? (
              <p>当前无法定位占用会话。</p>
            ) : null}
            {notice.threadIds?.map((threadId, index) =>
              onOpenThread ? (
                <Button
                  key={threadId}
                  variant="outline"
                  onClick={() => {
                    void Promise.resolve(onOpenThread(threadId)).catch(
                      showError,
                    );
                  }}
                >
                  打开正在使用插件的会话 {index + 1}
                </Button>
              ) : null,
            )}
          </div>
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
