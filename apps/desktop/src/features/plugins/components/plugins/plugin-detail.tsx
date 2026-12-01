"use client";
import { PluginInformation } from "./plugin-presentation";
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
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Plus,
  Loader2,
  RefreshCw,
  Settings,
  Trash2,
  MoreHorizontal,
  History,
} from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuSeparator,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { pluginDetailErrorMessage } from "@/features/plugins/plugin-error-guidance";
import { Separator } from "@/components/ui/separator";
import { toast } from "@/components/ui/toast";
import { PluginActions } from "./plugin-actions";
import { PluginOperationProgress } from "./plugin-operation-progress";
import type { PluginQuickActionRunner } from "@/features/plugins/hooks/use-plugin-lifecycle";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { newRequestId, type PluginClient } from "@/features/plugins/client";
import type {
  PluginViewV3,
  PluginOperationV3,
} from "@/features/plugins/view-types";
import type { InitialConfigurationIntent } from "./plugin-detail-types";
import { PluginConfigurationPanel } from "./plugin-configuration-panel";
import { PluginSkillsPanel } from "./plugin-skills-panel";
import { PluginSubagentsPanel } from "./plugin-subagents-panel";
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
  const [operationSubmitting, setOperationSubmitting] = useState(false);
  const [startingOperation, setStartingOperation] = useState<{
    scope: string;
    previousId?: string;
  }>();
  const [versionSelection, setVersionSelection] = useState<{
    packageId: string;
    version: string | null;
  }>();
  const versions = client.versions(plugin.packageId);
  const currentVersion =
    plugin.installationState === "notInstalled"
      ? undefined
      : plugin.pluginVersion;
  const hasAlternateVersion = versions.some(
    (version) => version !== currentVersion,
  );
  const versionPickerOpen = versionSelection?.packageId === plugin.packageId;
  const selectedVersion = versionPickerOpen ? versionSelection.version : null;
  const canInstallVersion =
    !!selectedVersion &&
    versions.includes(selectedVersion) &&
    selectedVersion !== currentVersion;
  const openVersionPicker = () =>
    setVersionSelection({ packageId: plugin.packageId, version: null });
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
    intent: "connection" | "operation" | "update" | "toggle";
  }>();
  const [configurationPending, setConfigurationPending] = useState<{
    key: string;
    client: PluginClient;
    value: boolean;
  }>();
  const [notice, setNotice] = useState<{ key: string; message: string }>();
  const removalFailed =
    operation?.kind === "uninstall" && operation.state === "failed";
  const operationRunning =
    operation?.state === "queued" || operation?.state === "running";
  const toggleBusy =
    quickActionPending ||
    (pending?.key === identity && pending.intent === "toggle") ||
    (operationRunning && operation.kind !== "update");
  const resourceBusy =
    operationSubmitting ||
    pending?.key === identity ||
    (configurationPending?.key === promptScope &&
      configurationPending.client === client &&
      configurationPending.value) ||
    quickActionPending ||
    operationRunning;
  const showError = (error: unknown, inline = true) => {
    if (currentIdentity.current !== identity) return;
    const category =
      typeof error === "object" && error !== null && "category" in error
        ? String(error.category)
        : "resultUnknown";
    const message = pluginDetailErrorMessage(category);
    if (inline) setNotice({ key: promptScope, message });
    toast.add({ title: message, type: "error", timeout: 0 });
  };
  const request = () => ({
    packageId: plugin.packageId,
    expectedRevision: plugin.revision,
    requestId: newRequestId(),
  });
  const run = async (
    action: () => Promise<unknown>,
    intent: "operation" | "update" | "toggle" = "operation",
  ) => {
    if (intent === "toggle" ? toggleBusy : resourceBusy) return;
    const token = Symbol();
    setPending({ key: identity, token, intent });
    if (intent !== "toggle") setNotice(undefined);
    try {
      await (onRunQuickAction
        ? onRunQuickAction(plugin.packageId, action)
        : action());
      if (currentIdentity.current === identity) await onRefresh();
    } catch (error) {
      showError(error, intent !== "toggle");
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
      (startedOperation?.key === promptScope &&
        startedOperation.id === operation.operationId))
      ? operation
      : undefined;
  const register = (value: PluginOperationV3) => {
    if (currentIdentity.current === identity) {
      setStartedOperation({ key: promptScope, id: value.operationId });
      onOperationStarted?.(value);
    }
  };
  const startInstall = async (version?: string) => {
    const intent = request();
    const attempt = {
      packageId: intent.packageId,
      requestId: intent.requestId,
      operationId: undefined as string | undefined,
    };
    installAttempt.current = attempt;
    const result = version
      ? await client.startVersion(intent.packageId, version)
      : await client.install(intent);
    if (installAttempt.current !== attempt) return;
    attempt.operationId = result.operationId;
    register(result);
    await inspectInstall(result);
  };
  const startNewOperation = async (action: () => Promise<void>) => {
    const starting = { scope: promptScope, previousId: operation?.operationId };
    setStartingOperation(starting);
    try {
      await action();
    } finally {
      setStartingOperation((current) =>
        current === starting ? undefined : current,
      );
    }
  };
  const installed = plugin.installationState !== "notInstalled";
  const setupResult = operation
    ? management?.setupResult(operation.operationId)
    : undefined;
  const manageOperation = async (action: () => Promise<unknown>) => {
    if (operationSubmitting) return;
    setOperationSubmitting(true);
    try {
      await action();
    } catch (error) {
      const category =
        typeof error === "object" && error && "category" in error
          ? String(error.category)
          : "";
      toast.add({
        title:
          category === "pluginOperationInProgress"
            ? "插件正在处理当前步骤，请稍后再试。"
            : category === "resultUnknown"
              ? pluginDetailErrorMessage(category)
              : "未能提交插件操作，请刷新状态后重试。",
        type: "error",
      });
    } finally {
      setOperationSubmitting(false);
    }
  };
  const installOperation =
    operation?.kind === "install" || operation?.kind === "update"
      ? operation
      : undefined;
  const [dismissedOperation, setDismissedOperation] = useState<string>();
  const displayedOperation = installOperation?.targetVersion
    ? installOperation
    : operationForDisplay;
  const displayedOperationKey = displayedOperation
    ? `${displayedOperation.operationId}:${displayedOperation.revision}`
    : undefined;
  const visibleOperation =
    !displayedOperation?.discarded &&
    displayedOperationKey !== dismissedOperation
      ? displayedOperation
      : undefined;
  const menuBusy =
    !!resourceBusy ||
    (!!visibleOperation && visibleOperation.state !== "succeeded");
  const selection =
    setupResult?.selectionRequestId && installOperation ? (
      <div className="flex flex-wrap gap-2">
        {setupResult.options?.map((option) => (
          <Button
            key={option.id}
            variant="outline"
            size="sm"
            disabled={operationSubmitting}
            onClick={() =>
              void manageOperation(async () =>
                register(
                  await management.selectSetupOption(
                    installOperation.operationId,
                    setupResult.selectionRequestId!,
                    option.id,
                  ),
                ),
              )
            }
          >
            {option.label}
          </Button>
        ))}
      </div>
    ) : undefined;
  return (
    <article className="min-w-0">
      <aside aria-label="插件详情" className="flex min-w-0 flex-col gap-8">
        <PluginOperationProgress
          operation={visibleOperation}
          onDismiss={() => setDismissedOperation(displayedOperationKey)}
          selection={selection}
          submitting={operationSubmitting}
          starting={
            startingOperation?.scope === promptScope &&
            startingOperation.previousId === operation?.operationId
          }
          submittedId={
            startedOperation?.key === promptScope
              ? startedOperation.id
              : undefined
          }
          onCancel={
            onCancelOperation &&
            ((id) => manageOperation(() => onCancelOperation(id)))
          }
          onContinue={
            installOperation && !selection
              ? () => void manageOperation(() => management.retry(request()))
              : undefined
          }
          onDiscard={
            client.discardOperation && installOperation
              ? () =>
                  void manageOperation(async () => {
                    const discard = client.discardOperation;
                    if (discard)
                      register(await discard(installOperation.operationId));
                  })
              : undefined
          }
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
        </section>
        {management && installed ? (
          <PluginServerSettings
            key={JSON.stringify([plugin.packageId, plugin.pluginVersion])}
            client={management}
            packageId={plugin.packageId}
            packageEnabled={plugin.enabled}
            revision={plugin.revision}
            onRefresh={onRefresh}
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
          <div className="flex flex-wrap items-center gap-2">
            {!installed ? (
              <>
                <Button
                  disabled={!nativeRuntime || menuBusy || removalFailed}
                  onClick={() =>
                    void run(() => startNewOperation(startInstall))
                  }
                >
                  <Plus data-icon="inline-start" />
                  安装
                </Button>
                {versions.length > 1 ? (
                  <DropdownMenu>
                    <DropdownMenuTrigger
                      render={
                        <Button
                          aria-label="插件操作"
                          variant="outline"
                          size="icon"
                          disabled={menuBusy}
                        />
                      }
                    >
                      <MoreHorizontal aria-hidden="true" />
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        disabled={!nativeRuntime || removalFailed}
                        onClick={openVersionPicker}
                      >
                        <History />
                        选择版本
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                ) : null}
              </>
            ) : (
              <>
                <Switch
                  aria-label="启用插件"
                  checked={plugin.enabled}
                  disabled={!nativeRuntime || toggleBusy || removalFailed}
                  onCheckedChange={(enabled) => {
                    const act = () =>
                      client.setEnabled({ ...request(), enabled });
                    if (management && onRunQuickAction) {
                      void onRunQuickAction(plugin.packageId, act, (value) => ({
                        kind: "pluginToggle",
                        value,
                      })).catch((error) => showError(error, false));
                      return;
                    }
                    void run(async () => {
                      await act();
                      toast.add({
                        title: plugin.enabled ? "插件已关闭" : "插件已启用",
                        type: "success",
                        timeout: undefined,
                      });
                    }, "toggle");
                  }}
                />
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={
                      <Button
                        aria-label="插件操作"
                        variant="outline"
                        size="icon"
                        disabled={menuBusy}
                      />
                    }
                  >
                    {pending?.key === identity &&
                    pending.intent !== "toggle" ? (
                      <Loader2 className="animate-spin" />
                    ) : (
                      <MoreHorizontal aria-hidden="true" />
                    )}
                  </DropdownMenuTrigger>
                  <DropdownMenuContent
                    align="end"
                    className="w-max max-w-(--available-width)"
                  >
                    <DropdownMenuGroup>
                      <DropdownMenuItem
                        disabled={!nativeRuntime || menuBusy || removalFailed}
                        onClick={() =>
                          void manageOperation(() =>
                            startNewOperation(async () => {
                              register(await client.update(request()));
                            }),
                          )
                        }
                      >
                        <RefreshCw />
                        更新最新版本
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        disabled={
                          !nativeRuntime ||
                          menuBusy ||
                          removalFailed ||
                          !hasAlternateVersion
                        }
                        onClick={openVersionPicker}
                      >
                        <History />
                        安装其他版本
                      </DropdownMenuItem>
                      {installed ? (
                        <DropdownMenuItem
                          disabled={!nativeRuntime || menuBusy}
                          onClick={() => setSettingsOpen(true)}
                        >
                          <Settings />
                          设置
                        </DropdownMenuItem>
                      ) : null}
                      <DropdownMenuSeparator />
                      <DropdownMenuItem
                        variant="destructive"
                        disabled={!nativeRuntime || menuBusy || removalFailed}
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
        <Dialog
          open={versionPickerOpen}
          onOpenChange={(open) => {
            if (!open) setVersionSelection(undefined);
          }}
        >
          <DialogContent className="sm:max-w-[380px]">
            <DialogHeader>
              <DialogTitle>
                {installed ? "安装其他版本" : "选择安装版本"}
              </DialogTitle>
              <DialogDescription>
                {currentVersion
                  ? `当前版本 ${currentVersion}`
                  : "选择要安装的版本。"}
              </DialogDescription>
            </DialogHeader>
            <Select
              value={selectedVersion}
              onValueChange={(version) =>
                setVersionSelection({ packageId: plugin.packageId, version })
              }
            >
              <SelectTrigger aria-label="选择版本" className="w-full">
                <SelectValue placeholder="选择版本" />
              </SelectTrigger>
              <SelectContent>
                {versions.map((version) => (
                  <SelectItem
                    key={version}
                    value={version}
                    disabled={version === currentVersion}
                  >
                    {version}
                    {version === currentVersion ? "　当前" : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <div className="flex justify-end">
              <Button
                disabled={
                  !nativeRuntime ||
                  menuBusy ||
                  removalFailed ||
                  !canInstallVersion
                }
                onClick={() => {
                  if (!canInstallVersion) return;
                  setVersionSelection(undefined);
                  void manageOperation(() =>
                    startNewOperation(async () => {
                      if (!installed) {
                        await startInstall(selectedVersion);
                        return;
                      }
                      register(
                        await client.startVersion(
                          plugin.packageId,
                          selectedVersion,
                        ),
                      );
                    }),
                  );
                }}
              >
                {canInstallVersion ? `安装 ${selectedVersion}` : "安装"}
              </Button>
            </div>
          </DialogContent>
        </Dialog>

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
        {notice?.key === promptScope ? (
          <div role="status" className="text-body text-muted-foreground">
            {notice.message}
          </div>
        ) : null}
        <PluginSkillsPanel
          key={`skills:${plugin.packageId}:${plugin.pluginVersion ?? ""}`}
          plugin={plugin}
          client={client}
          nativeRuntime={nativeRuntime}
          onRefresh={onRefresh}
        />
        {installed && management.listSubagents && management.readSubagent ? (
          <PluginSubagentsPanel
            key={`subagents:${plugin.packageId}:${plugin.pluginVersion ?? ""}`}
            client={management}
            packageId={plugin.packageId}
            packageEnabled={plugin.enabled}
            revision={plugin.revision}
            nativeRuntime={nativeRuntime}
          />
        ) : null}
        <PluginInformation plugin={plugin} client={client} />
      </aside>
    </article>
  );
}
