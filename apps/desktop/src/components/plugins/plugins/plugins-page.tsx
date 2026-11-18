"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAui } from "@assistant-ui/react";
import { useThreadLoading } from "@/components/chat/thread-loading-context";

import { useAgentServerRuntime } from "@/components/MyAssistant";
import {
  CatalogHeader,
  CatalogBreadcrumb,
  CatalogCategoryHeading,
} from "@/components/plugins/catalog-header";
import { CatalogSkeleton } from "@/components/plugins/catalog-skeleton";
import { catalogCategoryPresentation } from "@/lib/plugins/catalog-model";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
import { usePluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import { isPluginNativeRuntime, pluginFixtureLabel } from "plugin-client";

export function PluginsPage({
  kind = "plugin",
}: { kind?: "plugin" | "skill" } = {}) {
  return (
    <Suspense fallback={<CatalogSkeleton variant="list" />}>
      <PluginsPageContent kind={kind} />
    </Suspense>
  );
}

function PluginsPageContent({ kind }: { kind: "plugin" | "skill" }) {
  const path = kind === "skill" ? "/plugins/skills" : "/plugins";
  const label = kind === "skill" ? "技能" : "插件";
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);
  const runtime = usePluginRuntime();
  const {
    client,
    state,
    operations,
    quickActions,
    marketplaceRefreshing,
    marketplaceError,
    refreshMarketplace,
    refresh,
    registerOperation,
    cancelOperation,
    runQuickAction,
    canRetryUninstall,
    retryUninstall,
  } = runtime;
  const router = useRouter();
  const aui = useAui();
  const threadLoading = useThreadLoading();
  const searchParams = useSearchParams();
  const requestedPackage = searchParams.get("package");
  const view =
    searchParams.get("view") === "discover" ? "discover" : "installed";
  const packages =
    state.phase === "ready"
      ? state.plugins.filter(
          (plugin) => (plugin.catalogKind ?? "plugin") === kind,
        )
      : [];
  const categories = packages.length
    ? [...new Set(packages.map((p) => p.presentation.category).filter(Boolean))]
    : [];
  const requestedCategory = searchParams.get("category");
  const categoryPage =
    requestedCategory && categories.includes(requestedCategory)
      ? requestedCategory
      : null;
  const selectedCategory = categoryPage ?? categoryFilter;
  const changeView = (value: "discover" | "installed") => {
    const next = new URLSearchParams(searchParams);
    next.delete("package");
    if (value === "discover") next.set("view", "discover");
    else next.delete("view");
    router.replace(`${path}?${next}`, { scroll: false });
  };
  const openCategory = (id: string | null) => {
    const next = new URLSearchParams(searchParams);
    next.delete("package");
    if (id) next.set("category", id);
    else next.delete("category");
    router.push(`${path}?${next}`, { scroll: false });
  };

  const agent = useAgentServerRuntime();
  const selectedPlugin = packages.find(
    (plugin) => plugin.packageId === requestedPackage,
  );

  const visiblePlugins = packages.filter((plugin) => {
    const installed = plugin.installationState !== "notInstalled";
    return (
      (view === "installed" ? installed : plugin.inMarketplace !== false) &&
      (!selectedCategory ||
        plugin.presentation.category === selectedCategory) &&
      `${plugin.displayName} ${plugin.description ?? plugin.presentation.description ?? ""}`
        .toLocaleLowerCase()
        .includes(search.trim().toLocaleLowerCase())
    );
  });

  const selectPackage = (packageId: string) => {
    const next = new URLSearchParams(searchParams.toString());
    next.set("package", packageId);
    router.push(`${path}?${next.toString()}`, { scroll: false });
  };
  const closeDetail = () => {
    const next = new URLSearchParams(searchParams.toString());
    next.delete("package");
    router.push(`${path}${next.size ? `?${next.toString()}` : ""}`, {
      scroll: false,
    });
  };

  if (selectedPlugin) {
    return (
      <main className="h-full min-h-0">
        <div className="h-full min-h-0">
          {pluginFixtureLabel ? (
            <p role="note" className="mb-4 text-body text-muted-foreground">
              {pluginFixtureLabel}
            </p>
          ) : null}
          <PluginDetailPage
            key={`${selectedPlugin.packageId}:${agent.state.phase === "ready" ? agent.state.connection.agentServerUrl : "offline"}`}
            client={client}
            connection={
              agent.state.phase === "ready" ? agent.state.connection : undefined
            }
            nativeRuntime={isPluginNativeRuntime()}
            onRefresh={() => refresh(selectedPlugin.packageId)}
            onOperationStarted={registerOperation}
            onCancelOperation={cancelOperation}
            onRetryUninstall={
              operations[selectedPlugin.packageId] &&
              canRetryUninstall(
                operations[selectedPlugin.packageId]!.operationId,
              )
                ? retryUninstall
                : undefined
            }
            onRunQuickAction={runQuickAction}
            quickActionPending={quickActions[selectedPlugin.packageId]}
            operation={operations[selectedPlugin.packageId]}
            plugin={selectedPlugin}
            onClose={closeDetail}
            onOpenThread={async (threadId) => {
              if (threadLoading) await threadLoading.selectThread(threadId);
              else await aui.threads().switchToThread(threadId);
              router.push("/");
            }}
          />
        </div>
      </main>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      {categoryPage ? (
        <CatalogBreadcrumb
          kind={kind}
          title={catalogCategoryPresentation(categoryPage).name}
          onBack={() => openCategory(null)}
        />
      ) : null}
      <main className="min-h-0 flex-1 overflow-y-auto p-6 [scrollbar-gutter:stable] lg:p-8">
        <div className="mx-auto max-w-6xl space-y-6">
          <CatalogHeader
            kind={kind}
            view={view}
            search={search}
            category={categoryFilter}
            categories={categories}
            categoryPage={categoryPage}
            onSearch={setSearch}
            onCategoryChange={setCategoryFilter}
            onViewChange={changeView}
            onKindChange={(nextKind) => {
              if (nextKind !== kind)
                router.push(
                  `${nextKind === "skill" ? "/plugins/skills" : "/plugins"}${view === "discover" ? "?view=discover" : ""}`,
                );
            }}
            onRefresh={() =>
              void runtime
                .feedback("刷新市场", async () => {
                  await refreshMarketplace();
                })
                .catch(() => undefined)
            }
            refreshing={marketplaceRefreshing}
          />
          {pluginFixtureLabel ? (
            <p
              className="rounded-[var(--ds-radius-small)] border border-dashed p-3 text-body"
              role="note"
            >
              {pluginFixtureLabel}
            </p>
          ) : null}
          {marketplaceError ? (
            <p role="alert">
              {marketplaceError.category === "marketplaceNotPublished"
                ? "官方插件市场的新目录尚未发布。"
                : `市场刷新失败：${marketplaceError.category}`}
            </p>
          ) : null}
          {state.phase === "loading" ? (
            <CatalogSkeleton variant={categoryPage ? "category" : "list"} />
          ) : null}
          {state.phase === "failed" ? (
            <p role="alert">
              {state.error.category === "marketplaceNotPublished"
                ? "官方插件市场的新目录尚未发布。"
                : `插件目录不可用：${state.error.category}`}
            </p>
          ) : null}
          {state.phase === "ready" ? (
            <section className="space-y-4" aria-label={`${label}目录内容`}>
              {(selectedCategory
                ? [selectedCategory]
                : [
                    ...new Set(
                      visiblePlugins.map(
                        (p) => p.presentation.category || null,
                      ),
                    ),
                  ]
              ).map((category) => (
                <div key={category ?? "uncategorized"} className="space-y-4">
                  {category && !selectedCategory ? (
                    <CatalogCategoryHeading
                      id={category}
                      onOpen={() => openCategory(category)}
                    />
                  ) : null}
                  <ul
                    aria-label={`${label}目录`}
                    className="grid gap-3 md:grid-cols-2"
                  >
                    {visiblePlugins
                      .filter(
                        (plugin) =>
                          (plugin.presentation.category || null) === category,
                      )
                      .map((plugin) => (
                        <li key={plugin.packageId}>
                          <PluginItem
                            plugin={plugin}
                            onSelect={() => selectPackage(plugin.packageId)}
                          />
                        </li>
                      ))}
                  </ul>
                </div>
              ))}
              {visiblePlugins.length === 0 ? (
                <p className="py-12 text-center text-muted-foreground">
                  没有符合条件的{label}。
                </p>
              ) : null}
            </section>
          ) : null}
        </div>
      </main>
    </div>
  );
}
