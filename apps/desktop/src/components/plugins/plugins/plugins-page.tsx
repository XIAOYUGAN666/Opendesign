"use client";

import { RefreshCw } from "lucide-react";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { useAgentServerRuntime } from "@/components/MyAssistant";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { PluginDetailDialog } from "@/components/plugins/plugins/plugin-detail-dialog";
import { usePluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { isPluginNativeRuntime, pluginFixtureLabel } from "plugin-host-client";

export function PluginsPage() {
  return (
    <Suspense fallback={<p role="status">正在读取插件目录…</p>}>
      <PluginsPageContent />
    </Suspense>
  );
}

function PluginsPageContent() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | "installed" | "running">("all");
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
      ? state.plugins.find((plugin) => plugin.packageId === requestedPackage)
      : undefined;

  const visiblePlugins =
    state.phase === "ready"
      ? state.plugins.filter((plugin) => {
          const installed = plugin.detail.installationState !== "notInstalled";
          const running =
            plugin.detail.kind === "dlubalRfem"
              ? plugin.detail.processState === "running"
              : plugin.detail.providerState === "running";
          return (
            (filter === "all" ||
              (filter === "installed" && installed) ||
              (filter === "running" && running)) &&
            `${plugin.displayName} ${plugin.presentation.summary}`
              .toLocaleLowerCase()
              .includes(search.toLocaleLowerCase())
          );
        })
      : [];

  const selectPackage = (packageId: string) => {
    const next = new URLSearchParams(searchParams.toString());
    next.set("package", packageId);
    router.push(`/plugins?${next.toString()}`, { scroll: false });
  };
  const closeDetail = () => {
    const next = new URLSearchParams(searchParams.toString());
    next.delete("package");
    router.push(`/plugins${next.size ? `?${next.toString()}` : ""}`, {
      scroll: false,
    });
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
          <section className="space-y-4" aria-label="插件目录内容">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div
                className="flex items-center gap-1"
                role="group"
                aria-label="筛选插件"
              >
                {(["all", "installed", "running"] as const).map((value) => (
                  <Button
                    key={value}
                    size="sm"
                    variant={filter === value ? "secondary" : "ghost"}
                    onClick={() => setFilter(value)}
                  >
                    {
                      { all: "全部", installed: "已安装", running: "运行中" }[
                        value
                      ]
                    }
                  </Button>
                ))}
              </div>
              <Input
                aria-label="搜索插件"
                className="w-full sm:w-64"
                onChange={(event) => setSearch(event.target.value)}
                placeholder="搜索插件"
                type="search"
                value={search}
              />
            </div>
            <ul aria-label="插件目录" className="grid gap-3 md:grid-cols-2">
              {visiblePlugins.map((plugin) => (
                <li key={plugin.packageId}>
                  <PluginItem
                    onSelect={() => selectPackage(plugin.packageId)}
                    plugin={plugin}
                  />
                </li>
              ))}
            </ul>
            {visiblePlugins.length === 0 ? (
              <p className="py-12 text-center text-muted-foreground">
                没有符合条件的插件。
              </p>
            ) : null}
            {selectedPlugin ? (
              <PluginDetailDialog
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
                onClose={closeDetail}
              />
            ) : null}
          </section>
        ) : null}
      </div>
    </main>
  );
}
