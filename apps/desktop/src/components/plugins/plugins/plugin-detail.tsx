"use client";
import { PluginCapabilities, PluginLinks } from "./plugin-presentation";
import { OverviewList } from "./overview-list";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { MoreHorizontal } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  pluginConnectionStatus,
  pluginDetailErrorMessage,
} from "@/lib/plugins/plugin-error-guidance";
import { Separator } from "@/components/ui/separator";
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
import type { InitialConfigurationIntent } from "./plugin-detail-types";
import { PluginConfigurationPanel } from "./plugin-configuration-panel";
import { PluginSkillsPanel } from "./plugin-skills-panel";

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
  const [uninstallScope, setUninstallScope] = useState<string | null>(null);
  const installAttempt = useRef<{
    packageId: string;
    requestId: string;
    operationId?: string;
    checked?: boolean;
  } | null>(null);
  const promptedInstallOperations = useRef(new Set<string>());
  const promptScope = `${plugin.packageId}\0${connection?.agentServerUrl}\0${connection?.uiAccessToken}\0${connection?.assistantId}`;
  const [registeredVerifyAction, setVerifyAction] = useState<{
    scope: string;
    client: PluginHostClient;
    action: { run: () => void; disabled: boolean; pending: boolean };
  } | null>(null);
  const verifyAction =
    registeredVerifyAction?.scope === promptScope &&
    registeredVerifyAction.client === client
      ? registeredVerifyAction.action
      : null;
  const handleVerifyActionChange = useCallback(
    (action: { run: () => void; disabled: boolean; pending: boolean } | null) =>
      setVerifyAction(action ? { scope: promptScope, client, action } : null),
    [promptScope, client],
  );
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
  const uninstallOpen = uninstallScope === identity;
  const currentIdentity = useRef(identity);
  useLayoutEffect(() => {
    currentIdentity.current = identity;
    return () => {
      currentIdentity.current = "";
    };
  }, [identity]);
  const [snapshot, setSnapshot] = useState<{ key: string; value: Snapshot }>();
  const [rhinoReconnectPending, setRhinoReconnectPending] = useState<string | null>(null);
  const [pending, setPending] = useState<{ key: string; token: symbol }>();
  const [permissionPending, setPermissionPending] = useState<{
    key: string;
    client: PluginHostClient;
    token: symbol;
  }>();
  const preferenceScope = useRef<{
    key: string;
    client: PluginHostClient;
  } | null>(null);
  useLayoutEffect(() => {
    preferenceScope.current = { key: promptScope, client };
    return () => {
      preferenceScope.current = null;
    };
  }, [promptScope, client]);
  const samePreferenceScope = () =>
    preferenceScope.current?.key === promptScope &&
    preferenceScope.current.client === client;
  const metadataEpoch = useRef(0);
  const [metadataRefresh, setMetadataRefresh] = useState(0);
  const [configurationPending, setConfigurationPending] = useState<{
    key: string;
    client: PluginHostClient;
    value: boolean;
  }>();
  const [notice, setNotice] = useState<{
    key: string;
    message: string;
    threadIds?: readonly string[];
    source?: "metadata" | "reconnect";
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
  const permissionBusy =
    (permissionPending?.key === promptScope &&
      permissionPending.client === client) ||
    pending?.key === identity ||
    operation?.state === "queued" ||
    operation?.state === "running";
  const resourceBusy =
    pending?.key === identity ||
    (configurationPending?.key === promptScope &&
      configurationPending.client === client &&
      configurationPending.value) ||
    quickActionPending ||
    operation?.state === "queued" ||
    operation?.state === "running";
  const showError = useCallback(
    (error: unknown, source?: "metadata" | "reconnect") => {
      if (preferenceScope.current?.key !== promptScope || preferenceScope.current.client !== client) return;
      if (source === "metadata" && currentIdentity.current !== identity) return;
      const noticeIdentity = currentIdentity.current;
      if (!noticeIdentity) return;
      const token = Symbol();
      noticeToken.current = token;
      const category =
        typeof error === "object" && error !== null && "category" in error
          ? String(error.category)
          : "resultUnknown";
      setNotice({
        key: noticeIdentity,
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
              currentIdentity.current !== noticeIdentity ||
              noticeToken.current !== token
            )
              return;
            setNotice({
              key: noticeIdentity,
              message: pluginDetailErrorMessage(category),
              threadIds: tools.activeThreadIds,
            });
          })
          .catch(() => {
            if (
              currentIdentity.current !== noticeIdentity ||
              noticeToken.current !== token
            )
              return;
            setNotice({
              key: noticeIdentity,
              message: `${pluginDetailErrorMessage(category)} 当前无法定位占用会话。`,
              threadIds: [],
            });
          });
      }
    },
    [identity, promptScope, client, connection, plugin.packageId],
  );
  const permissionError = useRef(showError);
  useLayoutEffect(() => {
    permissionError.current = showError;
  }, [showError]);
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
    const readEpoch = metadataEpoch.current;
    const agent = createPluginAgentClient(connection);
    void Promise.all([
      agent.tools(plugin.packageId),
      agent.preferences(plugin.packageId),
    ])
      .then(([tools, preferences]) => {
        if (active && readEpoch === metadataEpoch.current) {
          setSnapshot({ key: identity, value: { tools, preferences } });
          setNotice((previous) =>
            previous?.key === identity && previous.source === "metadata"
              ? undefined
              : previous,
          );
        }
      })
      .catch((error) => {
        if (active && readEpoch === metadataEpoch.current)
          showError(error, "metadata");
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
    metadataRefresh,
  ]);
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const run = async (action: () => Promise<unknown>, source?: "reconnect") => {
    if (resourceBusy) return;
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
      showError(error, source);
    } finally {
      setPending((value) => (value?.token === token ? undefined : value));
    }
  };
  const permission = async (
    changes: readonly components["schemas"]["ToolPreferenceV2"][],
  ) => {
    if (!connection || !current || permissionBusy) return;
    const token = Symbol();
    setPermissionPending({ key: promptScope, client, token });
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
        .map(
          (item) =>
            changes.find(
              (change) =>
                change.nativeToolName === item.nativeToolName &&
                change.semanticFingerprint === item.semanticFingerprint,
            ) ?? item,
        );
      await agent.updatePreferences(plugin.packageId, {
        identity: current.tools.identity,
        expectedRevision: current.preferences.revision,
        tools,
      });
    } catch (error) {
      if (samePreferenceScope()) permissionError.current(error);
    } finally {
      try {
        const preferences = await agent.preferences(plugin.packageId);
        if (samePreferenceScope()) {
          if (currentIdentity.current === identity) {
            setSnapshot({ key: identity, value: { ...current, preferences } });
          } else {
            // A connection readback changed the Host revision while the Agent
            // preference write was pending. Reread current Agent authority;
            // an older metadata request must not overwrite that settlement.
            metadataEpoch.current += 1;
            setSnapshot(undefined);
            setMetadataRefresh((value) => value + 1);
          }
        }
      } catch (error) {
        if (samePreferenceScope()) permissionError.current(error);
      }
      setPermissionPending((value) =>
        value?.token === token ? undefined : value,
      );
    }
  };
  const register = (value: PluginOperationV3) => {
    if (currentIdentity.current === identity) onOperationStarted?.(value);
  };
  const installed = plugin.installationState !== "notInstalled";
  const waitingForRhinoActivation =
    plugin.packageId === "rhino" &&
    plugin.installationState === "activationPending";
  const connectorStatus = pluginConnectionStatus(plugin);
  const connectorCanRetry =
    installed &&
    !removalFailed &&
    (plugin.installationState === "repairRequired" ||
      (plugin.installationState === "activationPending" &&
        plugin.packageId !== "rhino" &&
        plugin.packageId !== "dlubal-rfem") ||
      installationIncomplete);
  const connectorRetryLabel = installationIncomplete
    ? operation.kind === "update"
      ? "继续本次更新"
      : "继续本次安装"
    : plugin.packageId === "rhino" || plugin.packageId === "dlubal-rfem"
      ? "修复安装"
      : "重试激活";
  return (
    <article className="min-w-0">
      <aside aria-label="插件详情" className="flex min-w-0 flex-col gap-8">
        <PluginOperationProgress
          operation={operation}
          onCancel={onCancelOperation}
          onRetry={onRetryUninstall ? (id) => run(() => onRetryUninstall(id)) : undefined}
          retryDisabled={!nativeRuntime || !!resourceBusy}
        />
        <section aria-label="概览" className="space-y-3">
          <h3 className="font-medium">概览</h3>
          <Separator className="h-px w-full" />
          <OverviewList
            description={
              plugin.presentation.interface?.longDescription ??
              plugin.description ??
              plugin.presentation.description
            }
          />
          <PluginCapabilities plugin={plugin} />
        </section>
        <section aria-label="连接器" className="space-y-3">
          <h3 className="font-medium">连接器</h3>
          <Separator className="h-px w-full" />
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-medium">{plugin.displayName}</p>
            <Badge
              role="status"
              className="h-auto min-h-5 max-w-full whitespace-normal py-1 text-left leading-snug"
            >
              {connectorStatus}
            </Badge>
            {(plugin.packageId === "rhino" ||
              plugin.packageId === "dlubal-rfem") &&
            installed ? (
              <Button
                variant="outline"
                size="sm"
                className="ml-auto"
                disabled={
                  !nativeRuntime ||
                  !!resourceBusy ||
                  removalFailed ||
                  !plugin.enabled ||
                  (plugin.packageId === "dlubal-rfem" &&
                    (!verifyAction || verifyAction.disabled))
                }
                onClick={() =>
                  plugin.packageId === "dlubal-rfem"
                    ? verifyAction?.run()
                    : void (async () => {
                        setRhinoReconnectPending(promptScope);
                        try {
                          await run(async () => {
                            const result = await client.reconnect(request());
                            if (!result.engineeringReady) throw { category: "bridgeRejected" };
                          }, "reconnect");
                        } finally {
                          setRhinoReconnectPending((current) => current === promptScope ? null : current);
                        }
                      })()
                }
              >
                {verifyAction?.pending || rhinoReconnectPending === promptScope ? "正在重新连接…" : "重新连接"}
              </Button>
            ) : null}
            {connectorCanRetry ||
            (plugin.packageId !== "dlubal-rfem" && verifyAction) ? (
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={
                    <Button
                      aria-label="连接器操作"
                      variant="outline"
                      size="icon"
                      className="ml-auto"
                    />
                  }
                >
                  <MoreHorizontal aria-hidden="true" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuGroup>
                    {connectorCanRetry ? (
                      <DropdownMenuItem
                        disabled={
                          !nativeRuntime || !!resourceBusy || removalFailed
                        }
                        onClick={() => void run(() => client.retry(request()))}
                      >
                        {connectorRetryLabel}
                      </DropdownMenuItem>
                    ) : null}
                    {plugin.packageId !== "dlubal-rfem" && verifyAction ? (
                      <DropdownMenuItem
                        disabled={verifyAction.disabled}
                        onClick={verifyAction.run}
                      >
                        验证连接
                      </DropdownMenuItem>
                    ) : null}
                  </DropdownMenuGroup>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : null}
          </div>
          {plugin.packageId === "dlubal-rfem" &&
          plugin.connectionSettings.observation?.lastVerifiedAt ? (
            <p className="text-xs text-muted-foreground">
              上次连接确认：
              {new Date(
                plugin.connectionSettings.observation.lastVerifiedAt,
              ).toLocaleString()}
            </p>
          ) : null}
          {waitingForRhinoActivation &&
          !(
            operation?.state === "succeeded" &&
            (operation.kind === "install" || operation.kind === "update")
          ) ? (
            <p className="text-sm leading-relaxed text-muted-foreground">
              请手动启动 Rhino；如果 Rhino
              已打开，请保存工作后重新启动，以加载软件内插件。
            </p>
          ) : null}
          {plugin.error ? (
            <p role="status" className="text-sm text-muted-foreground">
              {pluginDetailErrorMessage(plugin.error)}
            </p>
          ) : null}
          {installed && plugin.connectionSettings.secretSlots.length > 0 ? (
            <PluginConfigurationPanel
              plugin={plugin}
              client={client}
              initialIntent={configurationIntent}
              onInitialIntentConsumed={() => onConfigurationIntentConsumed?.()}
              nativeRuntime={nativeRuntime}
              busy={!!resourceBusy || removalFailed}
              onRefresh={onRefresh}
              onRunQuickAction={onRunQuickAction}
              onVerifyActionChange={handleVerifyActionChange}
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
          <PluginActions target={actionsTarget}>
            <div className="flex flex-wrap gap-2">
              {!installed ? (
                <Button
                  disabled={!nativeRuntime || resourceBusy || removalFailed}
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
                      disabled={!nativeRuntime || resourceBusy || removalFailed}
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
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button
                          aria-label="插件操作"
                          variant="outline"
                          size="icon"
                        />
                      }
                    >
                      <MoreHorizontal aria-hidden="true" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuGroup>
                        <DropdownMenuItem
                          disabled={
                            !nativeRuntime || !!resourceBusy || removalFailed
                          }
                          onClick={() =>
                            void run(async () => {
                              register(await client.update(request()));
                            })
                          }
                        >
                          更新
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          variant="destructive"
                          disabled={
                            !nativeRuntime || !!resourceBusy || removalFailed
                          }
                          onClick={() => setUninstallScope(identity)}
                        >
                          卸载
                        </DropdownMenuItem>
                      </DropdownMenuGroup>
                    </DropdownMenuContent>
                  </DropdownMenu>
                  <AlertDialog
                    key={identity}
                    open={uninstallOpen}
                    onOpenChange={(open) => {
                      setUninstallScope(open ? identity : null);
                      if (open) installAttempt.current = null;
                      onInteractivityChange?.(!open);
                    }}
                  >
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
                          disabled={
                            !nativeRuntime || resourceBusy || removalFailed
                          }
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
          {notice?.key === identity && !(notice.source === "reconnect" && plugin.engineeringReady) ? (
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
          <PluginToolsPanel
            runtime={current?.tools}
            preferences={current?.preferences}
            busy={permissionBusy}
            onPreference={(change) => void permission(change)}
          />
        </section>
        <PluginSkillsPanel
          key={`${plugin.packageId}:${plugin.revision}`}
          plugin={plugin}
          client={client}
          nativeRuntime={nativeRuntime}
          onRefresh={onRefresh}
        />
        <section aria-label="信息" className="space-y-3">
          <h3 className="font-medium">信息</h3>
          <Separator className="h-px w-full" />
          <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-4 gap-y-3 text-sm">
            {plugin.presentation.author ? (
              <>
                <dt className="text-muted-foreground">开发者</dt>
                <dd className="min-w-0 break-words">
                  {plugin.presentation.author}
                </dd>
              </>
            ) : null}
            <dt className="text-muted-foreground">类别</dt>
            <dd className="min-w-0 break-words">
              {plugin.presentation.category}
            </dd>
            {(plugin.pluginVersion ?? plugin.presentation.version) ? (
              <>
                <dt className="text-muted-foreground">版本</dt>
                <dd className="min-w-0 break-words">
                  {plugin.pluginVersion ?? plugin.presentation.version}
                </dd>
              </>
            ) : null}
          </dl>
          <PluginLinks plugin={plugin} client={client} />
        </section>
      </aside>
    </article>
  );
}
