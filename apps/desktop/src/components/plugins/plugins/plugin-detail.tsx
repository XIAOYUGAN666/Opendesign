"use client";

import { useEffect, useState } from "react";

import { DlubalRfemDetail } from "@/components/plugins/plugins/dlubal-rfem/detail";
import {
  RhinoDetail,
  type RhinoFixtureActions,
} from "@/components/plugins/plugins/rhino/detail";
import { PluginStatus } from "@/components/plugins/plugins/plugin-status";
import { PluginOperationProgress } from "@/components/plugins/plugins/plugin-operation-progress";
import { PluginToolsPanel } from "@/components/plugins/plugins/plugin-tools-panel";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  createPluginAgentClient,
  type PluginTools,
} from "@/lib/plugins/agent-client";
import {
  type PluginHostClient,
  type PluginPackageId,
} from "@/lib/plugins/client";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";
import type { PluginOperationV2 } from "@/lib/plugins/generated/host-contract";

function packageIdFor(plugin: PluginViewV1): PluginPackageId {
  switch (plugin.detail.kind) {
    case "dlubalRfem":
      return "dlubal-rfem";
    case "rhino":
      return "rhino";
  }
}

function errorCategory(caught: unknown): string {
  return typeof caught === "object" && caught !== null && "category" in caught
    ? String((caught as { category: unknown }).category)
    : "unknown";
}

export function PluginDetail({
  plugin,
  client,
  connection,
  nativeRuntime,
  onRefresh,
  fixtureActions,
  operation,
  onOperationStarted,
  onCancelOperation,
  onRunQuickAction,
  quickActionPending,
  insideDialog = false,
  actionsTarget,
}: {
  readonly plugin: PluginViewV1;
  readonly client: PluginHostClient;
  readonly connection?: AgentServerConnection;
  readonly nativeRuntime: boolean;
  readonly onRefresh: () => Promise<void>;
  readonly fixtureActions?: RhinoFixtureActions;
  readonly operation?: PluginOperationV2;
  readonly onOperationStarted?: (operation: PluginOperationV2) => void;
  readonly onCancelOperation?: (operationId: string) => Promise<unknown>;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly quickActionPending?: boolean;
  readonly insideDialog?: boolean;
  readonly actionsTarget?: HTMLDivElement | null;
}) {
  const toolStateKey = [
    packageIdFor(plugin),
    plugin.connectorInstanceId ?? "detached",
    plugin.generation ?? "no-generation",
    plugin.revision,
    plugin.detail.attachmentState,
    connection?.agentServerUrl ?? "no-agent",
  ].join("\u0000");
  const [toolState, setToolState] = useState<{
    readonly key: string;
    readonly value?: PluginTools;
  }>();
  const [preferencesBusy, setPreferencesBusy] = useState(false);
  const [preferenceNotice, setPreferenceNotice] = useState<{
    readonly key: string;
    readonly message: string;
  }>();
  const tools = toolState?.key === toolStateKey ? toolState.value : undefined;
  const preferenceMessage =
    preferenceNotice?.key === toolStateKey
      ? preferenceNotice.message
      : undefined;
  const connector = plugin.connectorInstanceId;
  const packageId = packageIdFor(plugin);

  useEffect(() => {
    let active = true;
    if (
      !connection ||
      !connector ||
      plugin.detail.attachmentState !== "attached"
    ) {
      return () => {
        active = false;
      };
    }
    void createPluginAgentClient(connection)
      .getTools(plugin)
      .then((value) => {
        if (active) setToolState({ key: toolStateKey, value });
      })
      .catch((caught: unknown) => {
        if (active) {
          setToolState({ key: toolStateKey });
          setPreferenceNotice({
            key: toolStateKey,
            message: pluginOperationMessage(errorCategory(caught)),
          });
        }
      });
    return () => {
      active = false;
    };
  }, [connection, connector, plugin, toolStateKey]);

  const updatePreferences = (
    changes: readonly {
      nativeToolName: string;
      enabled: boolean;
      approval: "ask" | "always_allow" | "block";
    }[],
  ) => {
    if (!connection || !connector || !tools || preferencesBusy) return;
    const current = tools;
    const byName = new Map(
      changes.map((change) => [change.nativeToolName, change]),
    );
    const nextTools = current.tools.map((tool) =>
      byName.has(tool.nativeToolName)
        ? { ...tool, ...byName.get(tool.nativeToolName)! }
        : tool,
    );
    setToolState({
      key: toolStateKey,
      value: { ...current, tools: nextTools },
    });
    setPreferencesBusy(true);
    setPreferenceNotice(undefined);

    void (async () => {
      const agent = createPluginAgentClient(connection);
      try {
        await agent.setPreferences(connector, {
          expectedGeneration: current.generation,
          expectedRevision: current.revision,
          tools: nextTools.map((tool) => ({
            nativeToolName: tool.nativeToolName,
            enabled: tool.enabled,
            approval: tool.approval,
          })),
        });
        const authoritative = await agent.getTools(plugin);
        setToolState({ key: toolStateKey, value: authoritative });
      } catch (caught) {
        setPreferenceNotice({
          key: toolStateKey,
          message: pluginOperationMessage(errorCategory(caught)),
        });
        try {
          const latestPlugin = await client.get(packageId);
          const authoritative = await agent.getTools(latestPlugin);
          setToolState({ key: toolStateKey, value: authoritative });
        } catch {
          setToolState({ key: toolStateKey, value: current });
        }
      } finally {
        setPreferencesBusy(false);
      }
    })();
  };

  const updatePreference = (
    nativeToolName: string,
    enabled: boolean,
    approval: "ask" | "always_allow" | "block",
  ) => updatePreferences([{ nativeToolName, enabled, approval }]);

  let packageDetail;
  switch (plugin.detail.kind) {
    case "dlubalRfem":
      packageDetail = (
        <DlubalRfemDetail
          client={client}
          connection={connection}
          nativeRuntime={nativeRuntime}
          onRefresh={onRefresh}
          onOperationStarted={onOperationStarted}
          onRunQuickAction={onRunQuickAction}
          operation={operation}
          quickActionPending={quickActionPending}
          actionsTarget={actionsTarget}
          plugin={{ ...plugin, detail: plugin.detail }}
        />
      );
      break;
    case "rhino":
      packageDetail = (
        <RhinoDetail
          client={client}
          fixtureActions={fixtureActions}
          nativeRuntime={nativeRuntime}
          onRefresh={onRefresh}
          onOperationStarted={onOperationStarted}
          onRunQuickAction={onRunQuickAction}
          operation={operation}
          quickActionPending={quickActionPending}
          actionsTarget={actionsTarget}
          plugin={{ ...plugin, detail: plugin.detail }}
        />
      );
      break;
    default: {
      const exhaustive: never = plugin.detail;
      return exhaustive;
    }
  }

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
            {plugin.detail.kind === "dlubalRfem" ? (
              <p className="text-sm text-muted-foreground">
                插件版本 {plugin.pluginVersion ?? "尚未安装"}
              </p>
            ) : null}
          </header>
        ) : null}
        <h3 className="font-medium">概览</h3>
        <ul className="list-disc space-y-2 pl-5 text-sm text-muted-foreground">
          {plugin.presentation.overview.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        {plugin.detail.kind === "dlubalRfem" ? (
          <PluginStatus plugin={plugin} />
        ) : null}
        <PluginOperationProgress
          onCancel={onCancelOperation}
          operation={operation}
          rhinoReady={plugin.detail.kind === "rhino" && plugin.detail.ready}
        />
        {packageDetail}
      </section>
      <div
        className={
          insideDialog ? "min-w-0 p-6 lg:min-h-0 lg:overflow-y-auto" : "min-w-0"
        }
      >
        <PluginToolsPanel
          busy={preferencesBusy}
          onPreference={updatePreference}
          onGroupPreference={updatePreferences}
          runtime={
            connection &&
            connector &&
            plugin.detail.attachmentState === "attached"
              ? tools
              : undefined
          }
        />
        {preferenceMessage ? (
          <p
            aria-live="polite"
            className="text-sm text-muted-foreground"
            role="status"
          >
            {preferenceMessage}
          </p>
        ) : null}
      </div>
    </article>
  );
}
