"use client";

import { RefreshCw } from "lucide-react";
import { useMemo, useState } from "react";

import { useAgentServerRuntime } from "@/components/MyAssistant";
import { PluginCard } from "@/components/plugins/plugin-card";
import { PluginDetail } from "@/components/plugins/plugin-detail";
import { Button } from "@/components/ui/button";
import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import {
  createPluginHostClient,
  isPluginNativeRuntime,
  pluginFixtureLabel,
} from "plugin-host-client";

export function PluginsPage() {
  const client = useMemo(() => createPluginHostClient(), []);
  const { state, refresh } = usePluginLifecycle(client);
  const [selectedId, setSelectedId] = useState("dlubal-rfem");
  const agent = useAgentServerRuntime();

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
                  onSelect={() => setSelectedId(plugin.packageId)}
                  plugin={plugin}
                  selected={plugin.packageId === selectedId}
                />
              ))}
            </nav>
            {state.plugins.find((plugin) => plugin.packageId === selectedId) ? (
              <PluginDetail
                client={client}
                connection={
                  agent.state.phase === "ready"
                    ? agent.state.connection
                    : undefined
                }
                nativeRuntime={isPluginNativeRuntime()}
                onRefresh={refresh}
                plugin={state.plugins.find(
                  (plugin) => plugin.packageId === selectedId,
                )!}
              />
            ) : null}
          </div>
        ) : null}
      </div>
    </main>
  );
}
