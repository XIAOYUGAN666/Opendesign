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

export function PluginsPage() {
  return (
    <Suspense fallback={<CatalogSkeleton variant="list" />}>
      <PluginsPageContent />
    </Suspense>
  );
}

function PluginsPageContent() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | "installed">("all");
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
    searchParams.get("view") === "installed" ? "installed" : "discover";
  const effectiveFilter = view === "installed" ? "installed" : filter;
  const categories =
    state.phase === "ready"
      ? [
          ...new Set(
            state.plugins.map((p) => p.presentation.category).filter(Boolean),
          ),
        ]
      : [];
  const requestedCategory = searchParams.get("category");
  const categoryPage =
    requestedCategory && categories.includes(requestedCategory)
      ? requestedCategory
      : null;
  const selectedCategory = categoryPage ?? categoryFilter;
  const changeView = (value: "discover" | "installed") => {
    setFilter(value === "installed" ? "installed" : "all");
    const next = new URLSearchParams(searchParams);
    next.delete("package");
    if (value === "installed") next.set("view", "installed");
    else next.delete("view");
    router.replace(`/plugins?${next}`, { scroll: false });
  };
  const openCategory = (id: string | null) => {
    const next = new URLSearchParams(searchParams);
    next.delete("package");
    if (id) next.set("category", id);
    else next.delete("category");
    router.push(`/plugins?${next}`, { scroll: false });
  };

  const agent = useAgentServerRuntime();
  const selectedPlugin =
    state.phase === "ready"
      ? state.plugins.find((plugin) => plugin.packageId === requestedPackage)
      : undefined;

  const visiblePlugins =
    state.phase === "ready"
      ? state.plugins.filter((plugin) => {
          const installed = plugin.installationState !== "notInstalled";
          return (
            (effectiveFilter === "all" ||
              (effectiveFilter === "installed" && installed)) &&
            (!selectedCategory ||
              plugin.presentation.category === selectedCategory) &&
            `${plugin.displayName} ${plugin.description ?? plugin.presentation.description ?? ""}`
              .toLocaleLowerCase()
              .includes(search.trim().toLocaleLowerCase())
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
            onRefresh={refresh}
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
          kind="plugin"
          title={catalogCategoryPresentation(categoryPage).name}
          onBack={() => openCategory(null)}
        />
      ) : null}
      <main className="min-h-0 flex-1 overflow-y-auto p-6 [scrollbar-gutter:stable] lg:p-8">
        <div className="mx-auto max-w-6xl space-y-6">
          <CatalogHeader
            kind="plugin"
            view={effectiveFilter === "installed" ? "installed" : "discover"}
            search={search}
            category={categoryFilter}
            categories={categories}
            categoryPage={categoryPage}
            onSearch={setSearch}
            onCategoryChange={setCategoryFilter}
            onViewChange={changeView}
            onKindChange={(kind) => {
              if (kind === "skill")
                router.push(
                  `/plugins/skills${effectiveFilter === "installed" ? "?view=installed" : ""}`,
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
            <section className="space-y-4" aria-label="插件目录内容">
              {(categoryPage || selectedCategory || categories.length === 0
                ? [null]
                : [
                    ...new Set(
                      visiblePlugins.map(
                        (p) => p.presentation.category || null,
                      ),
                    ),
                  ]
              ).map((category) => (
                <div key={category ?? "uncategorized"} className="space-y-4">
                  {category ? (
                    <CatalogCategoryHeading
                      id={category}
                      onOpen={() => openCategory(category)}
                    />
                  ) : null}
                  <ul
                    aria-label="插件目录"
                    className="grid gap-3 md:grid-cols-2"
                  >
                    {visiblePlugins
                      .filter(
                        (plugin) =>
                          !category ||
                          plugin.presentation.category === category,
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
                  没有符合条件的插件。
                </p>
              ) : null}
            </section>
          ) : null}
        </div>
      </main>
    </div>
  );
}
