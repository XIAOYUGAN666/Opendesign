"use client";

import { RefreshCw } from "lucide-react";
import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { useAgentServerRuntime } from "@/components/MyAssistant";
import { PluginCard } from "@/components/plugins/plugin-card";
import { PluginDetail } from "@/components/plugins/plugin-detail";
import { usePluginRuntime } from "@/components/plugins/plugin-runtime-provider";
import { Button } from "@/components/ui/button";
import { isPluginNativeRuntime, pluginFixtureLabel } from "plugin-host-client";

export function PluginsPage() {
  return (
    <Suspense fallback={<p role="status">正在读取插件目录…</p>}>
      <PluginsPageContent />
    </Suspense>
  );
}

function PluginsPageContent() {
  const {
    client,
    state,
    operations,
    quickActions,
    refresh,
    registerOperation,
    cancelOperation,
    runQuickAction,
  } = usePluginRuntime();
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedPackage = searchParams.get("package");
  const agent = useAgentServerRuntime();
  const fixtureActions = pluginFixtureLabel
    ? {
        registerBridge: () =>
          window.dispatchEvent(new Event("rhino-e2e:bridge-registered")),
        disconnect: () =>
          window.dispatchEvent(new Event("rhino-e2e:disconnected")),
        requireRepair: () =>
          window.dispatchEvent(new Event("rhino-e2e:repair-required")),
      }
    : undefined;
  const selectedPlugin =
    state.phase === "ready"
      ? (state.plugins.find(
          (plugin) => plugin.packageId === requestedPackage,
        ) ?? state.plugins[0])
      : undefined;

  const selectPackage = (packageId: string) => {
    const next = new URLSearchParams(searchParams.toString());
    next.set("package", packageId);
    router.push(`/plugins?${next.toString()}`, { scroll: false });
  };

  return (
    <main className="h-full overflow-y-auto p-6 lg:p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-3xl font-semibold tracking-tight">插件</h1>
            <p className="mt-1 text-muted-foreground">
              连接并管理本机工程软件能力。
            </p>
          </div>
          <Button
            aria-label="刷新插件"
            disabled={Object.values(quickActions).some(Boolean)}
            onClick={() => void refresh()}
            size="icon"
            variant="outline"
          >
            <RefreshCw aria-hidden="true" />
          </Button>
        </header>
        {pluginFixtureLabel ? (
          <p
            className="rounded-md border border-dashed p-3 text-sm"
            role="note"
          >
            {pluginFixtureLabel}
          </p>
        ) : null}
        {state.phase === "loading" ? (
          <p role="status">正在读取插件目录…</p>
        ) : null}
        {state.phase === "failed" ? (
          <p role="alert">插件目录不可用：{state.error.category}</p>
        ) : null}
        {state.phase === "ready" ? (
          <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
            <nav aria-label="插件目录" className="space-y-3">
              {state.plugins.map((plugin) => (
                <PluginCard
                  key={plugin.packageId}
                  onSelect={() => selectPackage(plugin.packageId)}
                  plugin={plugin}
                  selected={plugin.packageId === selectedPlugin?.packageId}
                />
              ))}
            </nav>
            {selectedPlugin ? (
              <PluginDetail
                client={client}
                connection={
                  agent.state.phase === "ready"
                    ? agent.state.connection
                    : undefined
                }
                nativeRuntime={isPluginNativeRuntime()}
                onRefresh={refresh}
                onOperationStarted={registerOperation}
                onCancelOperation={cancelOperation}
                onRunQuickAction={runQuickAction}
                quickActionPending={
                  quickActions[
                    selectedPlugin.packageId as "dlubal-rfem" | "rhino"
                  ]
                }
                operation={
                  operations[
                    selectedPlugin.packageId as "dlubal-rfem" | "rhino"
                  ]
                }
                fixtureActions={fixtureActions}
                plugin={selectedPlugin}
              />
            ) : null}
          </div>
        ) : null}
      </div>
    </main>
  );
}
