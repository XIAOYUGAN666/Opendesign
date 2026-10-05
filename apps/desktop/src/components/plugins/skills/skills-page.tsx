"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { FolderPlus, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useSkillCatalog } from "@/hooks/use-skill-catalog";
import { useAgentServerRuntime } from "@/components/MyAssistant";
import { skillBrowserFixtureLabel } from "@/lib/skills/host-client";
import { SkillCard } from "./skill-card";
import { SkillDetailDialog } from "./skill-detail-dialog";

export function SkillsPage() {
  return (
    <Suspense fallback={<p role="status">正在读取技能目录…</p>}>
      <SkillsPageContent />
    </Suspense>
  );
}

function SkillsPageContent() {
  const { state } = useAgentServerRuntime();
  const catalog = useSkillCatalog(
    state.phase === "ready" ? state.connection : undefined,
  );
  const router = useRouter();
  const params = useSearchParams();
  const selectedId = params.get("skill");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | "installed" | "available">(
    "all",
  );
  const pending = catalog.pendingImport;
  const selected =
    pending?.entry.id === selectedId
      ? pending.entry
      : catalog.entries.find((entry) => entry.id === selectedId);
  const visible = catalog.entries.filter(
    (entry) =>
      (filter === "all" ||
        (filter === "installed"
          ? entry.installState !== "available"
          : entry.installState === "available")) &&
      `${entry.name} ${entry.description}`
        .toLocaleLowerCase()
        .includes(search.toLocaleLowerCase()),
  );
  const open = (id: string) =>
    router.push(`/plugins/skills?skill=${encodeURIComponent(id)}`, {
      scroll: false,
    });
  const close = () => {
    catalog.actions.clearPendingImport();
    router.push("/plugins/skills", { scroll: false });
  };
  return (
    <main className="h-full overflow-y-auto p-6 lg:p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-3xl font-semibold tracking-tight">技能</h1>
            <p className="mt-1 text-muted-foreground">
              查看、安装和管理 Agent 可使用的技能。
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              aria-label="刷新技能"
              onClick={() =>
                void catalog.actions.reconcile().catch(() => catalog.refresh())
              }
              size="icon"
              variant="outline"
            >
              <RefreshCw aria-hidden="true" />
            </Button>
            <Button
              onClick={() =>
                void catalog.actions.pickFolder().then((result) => {
                  if (result) open(result.entry.id);
                })
              }
              variant="outline"
            >
              <FolderPlus aria-hidden="true" />
              导入本机技能
            </Button>
          </div>
        </header>
        {skillBrowserFixtureLabel ? (
          <p
            className="rounded-md border border-dashed p-3 text-sm"
            role="note"
          >
            {skillBrowserFixtureLabel}
          </p>
        ) : null}
        {catalog.phase === "loading" ? (
          <p role="status">正在读取技能目录…</p>
        ) : null}
        {catalog.phase === "failed" ? (
          <p role="alert">技能目录不可用：{catalog.error}</p>
        ) : null}
        {catalog.phase === "ready" ? (
          <section className="space-y-4" aria-label="技能目录内容">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div aria-label="筛选技能" className="flex gap-1" role="group">
                {(["all", "installed", "available"] as const).map((value) => (
                  <Button
                    key={value}
                    onClick={() => setFilter(value)}
                    size="sm"
                    variant={filter === value ? "secondary" : "ghost"}
                  >
                    {
                      { all: "全部", installed: "已安装", available: "未安装" }[
                        value
                      ]
                    }
                  </Button>
                ))}
              </div>
              <Input
                aria-label="搜索技能"
                className="w-full sm:w-64"
                onChange={(event) => setSearch(event.target.value)}
                placeholder="搜索技能"
                type="search"
                value={search}
              />
            </div>
            <ul aria-label="技能目录" className="grid gap-3 md:grid-cols-2">
              {visible.map((entry) => (
                <li key={entry.id}>
                  <SkillCard entry={entry} onOpen={() => open(entry.id)} />
                </li>
              ))}
            </ul>
            {visible.length === 0 ? (
              <p className="py-12 text-center text-muted-foreground">
                没有符合条件的技能。
              </p>
            ) : null}
          </section>
        ) : null}
        {selected ? (
          <SkillDetailDialog
            key={`${selected.id}:${pending?.token ?? "catalog"}`}
            catalog={catalog}
            entry={selected}
            onClose={close}
            pending={pending?.entry.id === selected.id ? pending : undefined}
          />
        ) : null}
      </div>
    </main>
  );
}
