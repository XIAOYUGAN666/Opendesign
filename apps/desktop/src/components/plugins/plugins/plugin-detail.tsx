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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import {
  Plus,
  Loader2,
  RefreshCw,
  Settings,
  Trash2,
  MoreHorizontal,
} from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuSeparator,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { pluginDetailErrorMessage } from "@/lib/plugins/plugin-error-guidance";
import { Separator } from "@/components/ui/separator";
import { toast } from "@/components/ui/toast";
import { CatalogOperationAction } from "@/components/plugins/catalog-card";
import { PluginActions } from "./plugin-actions";
import { PluginOperationProgress } from "./plugin-operation-progress";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import { newRequestId, type PluginClient } from "@/lib/plugins/client";
import type { PluginViewV3, PluginOperationV3 } from "@/lib/plugins/view-types";
import type { InitialConfigurationIntent } from "./plugin-detail-types";
import { PluginConfigurationPanel } from "./plugin-configuration-panel";
import { PluginSkillsPanel } from "./plugin-skills-panel";
import { PluginServerSettings } from "./plugin-server-settings";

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
  configurationIntent = null,
  onConfigurationIntentConsumed,
}: {
  readonly plugin: PluginViewV3;
  readonly client: PluginClient;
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
  const [settingsOpen, setSettingsOpen] = useState(false);
  const management = client;
  const [uninstallPreview, setUninstallPreview] =
    useState<
      Awaited<ReturnType<NonNullable<typeof management>["previewUninstall"]>>
    >();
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
          view.secretSlots.some(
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
  const [pending, setPending] = useState<{
    key: string;
    token: symbol;
    intent: "connection" | "operation" | "update";
  }>();
  const [configurationPending, setConfigurationPending] = useState<{
    key: string;
    client: PluginClient;
    value: boolean;
  }>();
  const [notice, setNotice] = useState<{
    key: string;
    message: string;
    threadIds?: readonly string[];
    source?: "metadata" | "reconnect";
  }>();
  const removalFailed =
    operation?.kind === "uninstall" && operation.state === "failed";
  const resourceBusy =
    pending?.key === identity ||
    (configurationPending?.key === promptScope &&
      configurationPending.client === client &&
      configurationPending.value) ||
    quickActionPending ||
    operation?.state === "queued" ||
    operation?.state === "running";
  const showError = (error: unknown) => {
    if (currentIdentity.current !== identity) return;
    const category =
      typeof error === "object" && error !== null && "category" in error
        ? String(error.category)
        : "resultUnknown";
    const message = pluginDetailErrorMessage(category);
    setNotice({ key: identity, message });
    toast.add({ title: message, type: "error", timeout: 0 });
  };
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const run = async (
    action: () => Promise<unknown>,
    intent: "operation" | "update" = "operation",
  ) => {
    if (resourceBusy) return;
    const token = Symbol();
    setPending({ key: identity, token, intent });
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
  const [startedOperation, setStartedOperation] = useState<{
    key: string;
    id: string;
  }>();
  const operationForDisplay =
    operation &&
    (operation.kind === "uninstall" ||
      operation.kind === "purge" ||
      operation.state === "cancelled" ||
      operation.state === "queued" ||
      operation.state === "running" ||
      (startedOperation?.key === identity &&
        startedOperation.id === operation.operationId))
      ? operation
      : undefined;
  const register = (value: PluginOperationV3) => {
    if (currentIdentity.current === identity) {
      setStartedOperation({ key: identity, id: value.operationId });
      onOperationStarted?.(value);
    }
  };
  const installed = plugin.installationState !== "notInstalled";
  const setupResult = operation
    ? management?.setupResult(operation.operationId)
    : undefined;
  const setupMessage = setupResult?.message ?? (
    setupResult?.reason === "elevationCancelled"
      ? "已取消 Windows 管理员授权，可以继续原安装。"
      : setupResult?.reason === "elevationUnavailable"
        ? "Windows 管理员授权无法启动，请检查系统状态后重试。"
        : undefined
  );
  return (
    <article className="min-w-0">
      <aside aria-label="插件详情" className="flex min-w-0 flex-col gap-8">
        {setupResult?.selectionRequestId && operation && management ? (
          <section aria-label="选择安装实例" className="space-y-2">
            <p>选择安装实例</p>
            {setupResult.options?.map((option) => (
              <Button
                key={option.id}
                variant="outline"
                onClick={() => {
                  void run(async () =>
                    register(
                      await management.selectSetupOption(
                        operation.operationId,
                        setupResult.selectionRequestId!,
                        option.id,
                      ),
                    ),
                  );
                }}
              >
                {option.label}
              </Button>
            ))}
          </section>
        ) : null}
        {setupMessage ? (
          <p role="status">{setupMessage}</p>
        ) : null}
        {management &&
        (operation?.state === "failed" || operation?.state === "cancelled") &&
        !setupResult?.selectionRequestId &&
        operation.kind !== "uninstall" ? (
          <Button
            variant="outline"
            onClick={() =>
              void run(async () => {
                await management.retry(request());
              })
            }
          >
            继续安装设置
          </Button>
        ) : null}
        {pending?.key === identity && pending.intent === "update" ? (
          <p role="status" className="text-body text-muted-foreground">
            正在检查最新版本并准备更新…
          </p>
        ) : null}
        <PluginOperationProgress
          operation={operationForDisplay}
          onRetry={
            onRetryUninstall
              ? (id) => run(() => onRetryUninstall(id))
              : undefined
          }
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
        {management && installed ? (
          <PluginServerSettings
            client={management}
            packageId={plugin.packageId}
            revision={plugin.revision}
          />
        ) : null}
        {installed ? (
          <PluginConfigurationPanel
            plugin={plugin}
            client={client}
            hideTrigger
            open={settingsOpen}
            onOpenChange={setSettingsOpen}
            initialIntent={configurationIntent}
            onInitialIntentConsumed={() => onConfigurationIntentConsumed?.()}
            nativeRuntime={nativeRuntime}
            busy={!!resourceBusy || removalFailed}
            onRefresh={onRefresh}
            onRunQuickAction={onRunQuickAction}
            onPendingChange={(value) =>
              setConfigurationPending({ key: promptScope, client, value })
            }
          />
        ) : null}
        <PluginActions target={actionsTarget}>
          <div className="flex flex-wrap gap-2">
            {operation &&
            (operation.state === "queued" || operation.state === "running") ? (
              <CatalogOperationAction
                operation={operation}
                onCancel={() => void onCancelOperation?.(operation.operationId)}
              />
            ) : !installed ? (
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
                <Plus data-icon="inline-start" />
                安装
              </Button>
            ) : (
              <>
                <Switch
                  aria-label="启用插件"
                  checked={plugin.enabled}
                  disabled={!nativeRuntime || resourceBusy || removalFailed}
                  onCheckedChange={(enabled) => {
                    const act = () =>
                      client.setEnabled({ ...request(), enabled });
                    if (management && onRunQuickAction) {
                      void onRunQuickAction(plugin.packageId, act, (value) => ({
                        kind: "pluginToggle",
                        value,
                      })).catch(showError);
                      return;
                    }
                    void run(async () => {
                      await act();
                      toast.add({
                        title: plugin.enabled ? "插件已关闭" : "插件已启用",
                        type: "success",
                        timeout: undefined,
                      });
                    });
                  }}
                />
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={
                      <Button
                        aria-label="插件操作"
                        variant="ghost"
                        size="icon"
                        disabled={!!resourceBusy}
                      />
                    }
                  >
                    {pending?.key === identity ? (
                      <Loader2 className="animate-spin" />
                    ) : (
                      <MoreHorizontal aria-hidden="true" />
                    )}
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
                          }, "update")
                        }
                      >
                        <RefreshCw />
                        更新
                      </DropdownMenuItem>
                      {management
                        ?.versions(plugin.packageId)
                        .filter((version) => version !== plugin.pluginVersion)
                        .map((version) => (
                          <DropdownMenuItem
                            key={version}
                            onClick={() =>
                              void run(async () =>
                                register(
                                  await management.startVersion(
                                    plugin.packageId,
                                    version,
                                  ),
                                ),
                              )
                            }
                          >
                            安装版本 {version}
                          </DropdownMenuItem>
                        ))}
                      {installed ? (
                        <DropdownMenuItem
                          disabled={!nativeRuntime || !!resourceBusy}
                          onClick={() => setSettingsOpen(true)}
                        >
                          <Settings />
                          设置
                        </DropdownMenuItem>
                      ) : null}
                      <DropdownMenuSeparator />
                      <DropdownMenuItem
                        variant="destructive"
                        disabled={
                          !nativeRuntime || !!resourceBusy || removalFailed
                        }
                        onClick={() =>
                          void run(async () => {
                            setUninstallPreview(
                              await management.previewUninstall(
                                plugin.packageId,
                              ),
                            );
                          })
                        }
                      >
                        <Trash2 />
                        卸载
                      </DropdownMenuItem>
                    </DropdownMenuGroup>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            )}
          </div>
        </PluginActions>
        {management ? (
          <Dialog
            open={!!uninstallPreview}
            onOpenChange={(open) => {
              if (!open) setUninstallPreview(undefined);
            }}
          >
            <DialogContent>
              <DialogHeader>
                <DialogTitle>卸载 {plugin.displayName}</DialogTitle>
                <DialogDescription>
                  将移除插件文件、设置和凭据。
                </DialogDescription>
              </DialogHeader>
              {uninstallPreview?.components?.map((component) => (
                <p key={component.label}>
                  {component.label} {component.version}
                </p>
              ))}
              {uninstallPreview?.retained?.map((component) => (
                <p key={component.label}>
                  保留 {component.label} · {component.reason}
                </p>
              ))}
              <DialogFooter>
                <Button
                  variant="outline"
                  onClick={() => setUninstallPreview(undefined)}
                >
                  取消
                </Button>
                <Button
                  variant="destructive"
                  onClick={() => {
                    setUninstallPreview(undefined);
                    void run(async () =>
                      register(await client.uninstall(request())),
                    );
                  }}
                >
                  卸载
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        ) : null}
        {notice?.key === identity ? (
          <div
            role="status"
            className="flex flex-col gap-2 text-body text-muted-foreground"
          >
            {notice.message}
          </div>
        ) : null}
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
          <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-4 gap-y-3 text-body">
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
