"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  Plus,
  Trash2,
  RefreshCw,
  Boxes,
  FileText,
  MoreHorizontal,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { SkillMarkdown, SkillPreviewDialog } from "./skill-preview-dialog";
import { useOptionalPluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import {
  CatalogHeader,
  CatalogBreadcrumb,
  CatalogCategoryHeading,
} from "@/components/plugins/catalog-header";
import { CatalogSkeleton } from "@/components/plugins/catalog-skeleton";
import { CatalogOperationAction } from "@/components/plugins/catalog-card";
import { PluginOperationProgress } from "@/components/plugins/plugins/plugin-operation-progress";
import { CatalogCard } from "@/components/plugins/catalog-card";
import {
  buildCatalogEntries,
  catalogEntryId,
  catalogEntryTitle,
  catalogEntryDescription,
  getCatalogCategory,
} from "@/lib/plugins/catalog-model";
import { toast } from "@/components/ui/toast";
import { pluginOperationMessage } from "@/lib/plugins/plugin-error-guidance";
import { catalogCategoryPresentation } from "@/lib/plugins/catalog-model";
import { OverviewList } from "@/components/plugins/plugins/overview-list";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type {
  PluginOperationV3,
  LocalCandidateView,
  LocalPackageView,
  AvailableSkillPackageView,
} from "@/lib/plugins/generated/host-contract.v3";
import type { LocalPackagesClient } from "@/lib/plugins/local-packages";

const nameOf = (pack: LocalPackageView) =>
  pack.skills.length === 1
    ? pack.skills[0].name
    : `${pack.skills[0]?.name ?? "本机"} 等 ${pack.skills.length} 项技能`;
const message = (error: unknown) =>
  typeof error === "object" &&
  error !== null &&
  "category" in error &&
  typeof error.category === "string"
    ? error.category
    : "hostUnavailable";

export function LocalPackagesPageContent({
  client,
  initialView,
  onNavigateKind,
  routeCategory,
  onNavigateCategory,
  onViewChange,
  selectedPackage,
  onSelectPackage,
}: {
  readonly client: LocalPackagesClient;
  readonly selectedPackage?: string | null;
  readonly onSelectPackage?: (id: string | undefined) => void;
  readonly initialView?: "discover" | "installed";
  readonly onNavigateKind?: (kind: "plugin" | "skill") => void;
  readonly routeCategory?: string | null;
  readonly onNavigateCategory?: (id: string | null) => void;
  readonly onViewChange?: (view: "discover" | "installed") => void;
}) {
  const runtimeValue = useOptionalPluginRuntime();
  const runtime = runtimeValue?.localClient === client ? runtimeValue : null;
  const runtimeRefresh = runtime?.refreshSkills;
  const [localPackages, setPackages] = useState<LocalPackageView[]>([]);
  const [localAvailable, setAvailable] = useState<AvailableSkillPackageView[]>(
    [],
  );
  const [localMarketError, setMarketError] = useState<string>();
  const packages = runtime?.skillPackages ?? localPackages;
  const available = runtime?.availableSkills ?? localAvailable;
  const marketError = runtime?.skillsError?.category ?? localMarketError;
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);
  const categories = [
    ...new Set(
      [
        ...available.map((item) => item.category),
        ...packages.map((item) => item.category),
      ].filter((value): value is string => !!value),
    ),
  ];
  const categoryPage =
    routeCategory && categories.includes(routeCategory) ? routeCategory : null;
  const selectedCategory = categoryPage ?? categoryFilter;
  const [localSelected, setLocalSelected] = useState<string>();
  const selected =
    selectedPackage === undefined
      ? localSelected
      : (selectedPackage ?? undefined);
  const setSelected = (id: string | undefined) => {
    setLocalSelected(id);
    onSelectPackage?.(id);
  };
  const selectedRef = useRef(selected);
  useLayoutEffect(() => {
    selectedRef.current = selected;
  }, [selected]);
  const [search, setSearch] = useState("");
  const [localFilter, setFilter] = useState<"all" | "installed">("all");
  const filter = initialView
    ? initialView === "installed"
      ? "installed"
      : "all"
    : localFilter;
  const [candidate, setCandidate] = useState<{
    value: LocalCandidateView;
    target?: LocalPackageView;
  }>();
  const [candidatePreview, setCandidatePreview] = useState<{
    id: string;
    markdown: string;
  }>();
  const [preview, setPreview] = useState<{
    id: string;
    name: string;
    description: string;
    markdown?: string;
    error?: boolean;
  }>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [error, setError] = useState<string>();
  const epoch = useRef(0);
  const previewEpoch = useRef(0);
  const refresh = useCallback(async () => {
    if (runtimeRefresh) {
      await runtimeRefresh();
      return;
    }
    const current = ++epoch.current;
    try {
      const [next, market] = await Promise.allSettled([
        client.list(),
        client.listAvailable(),
      ]);
      if (epoch.current === current) {
        if (next.status === "fulfilled") {
          setPackages(next.value);
          setError(undefined);
        } else setError(message(next.reason));
        if (market.status === "fulfilled") {
          setAvailable(market.value);
          setMarketError(undefined);
        } else setMarketError(message(market.reason));
      }
    } catch (caught) {
      if (epoch.current === current) setError(message(caught));
    }
  }, [client, runtimeRefresh]);
  useEffect(() => {
    const loadEpoch = epoch;
    const requestEpoch = previewEpoch;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) return refresh();
    });
    return () => {
      active = false;
      loadEpoch.current++;
      requestEpoch.current++;
    };
  }, [refresh]);
  const current = packages.find((item) => item.packageId === selected);
  const official = available.find((item) => item.packageId === selected);
  const selectedOperation = selected
    ? runtime?.operations[selected]
    : undefined;
  const operationPending =
    selectedOperation?.state === "queued" ||
    selectedOperation?.state === "running";
  const title =
    current && current.source === "official"
      ? (official?.name ?? current.packageId)
      : current
        ? nameOf(current)
        : official?.name;
  const matches = (value: string) =>
    value.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase());
  const pick = async (target?: LocalPackageView) => {
    setBusy(true);
    setError(undefined);
    try {
      const value = await client.pick(target?.packageId ?? null);
      if (value) {
        if (target && value.digest === target.digest) {
          await client.cancel(value.token);
          setNotice("技能包内容未改变，已保留原有信任和开关。");
          await refresh();
          return;
        }
        previewEpoch.current++;
        setCandidate({ value, target });
        setCandidatePreview(undefined);
      }
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (active && runtime?.takeSkillUpload()) void pick();
    });
    return () => {
      active = false;
    };
  });
  const cancel = async () => {
    if (!candidate || busy) return;
    const value = candidate.value;
    setBusy(true);
    try {
      await client.cancel(value.token);
      previewEpoch.current++;
      setCandidate(undefined);
      setCandidatePreview(undefined);
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  };
  const confirm = async () => {
    if (!candidate || busy) return;
    setBusy(true);
    setError(undefined);
    try {
      let result;
      try {
        result = await client.confirm(
          candidate.value.token,
          candidate.value.digest,
          candidate.target?.revision ?? null,
        );
      } catch (caught) {
        if (message(caught) !== "resultUnknown") throw caught;
        result = await client.reconcileConfirmation(
          candidate.value.token,
          candidate.value.digest,
        );
        if (!result) throw caught;
      }
      window.dispatchEvent(new Event("package-skills-changed"));
      previewEpoch.current++;
      setCandidate(undefined);
      setCandidatePreview(undefined);
      setSelected(result.package.packageId);
      setNotice(
        result.synced ? "技能包已同步。" : "技能包已保存，尚未同步到 Agent。 ",
      );
      setPackages((previous) => [
        ...previous.filter(
          (item) => item.packageId !== result.package.packageId,
        ),
        result.package,
      ]);
      // Production reads from the shared runtime; the local snapshot only serves
      // standalone consumers. Re-read the owner after the trust transaction.
      if (runtimeRefresh) await runtimeRefresh();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  };
  const showCandidateSkill = async (skillId: string) => {
    if (!candidate) return;
    const currentEpoch = ++previewEpoch.current;
    try {
      const markdown = await client.preview(candidate.value.token, skillId);
      if (previewEpoch.current === currentEpoch)
        setCandidatePreview({ id: skillId, markdown });
    } catch (caught) {
      if (previewEpoch.current === currentEpoch) setError(message(caught));
    }
  };
  const change = async (
    action: () => Promise<
      { package: LocalPackageView; synced: boolean } | PluginOperationV3
    >,
  ) => {
    if (busy) return;
    setBusy(true);
    setError(undefined);
    try {
      const result = await action();
      if ("operationId" in result) {
        setNotice(result.kind === "update" ? "正在更新…" : "正在安装…");
        await runtime?.registerSkillOperation(result);
        await refresh();
        return;
      }
      window.dispatchEvent(new Event("package-skills-changed"));
      setPackages((previous) => [
        ...previous.filter(
          (item) => item.packageId !== result.package.packageId,
        ),
        result.package,
      ]);
      const feedback = result.synced
        ? "技能设置已同步"
        : "技能设置已保存，等待 Agent 同步";
      toast.add({
        title: feedback,
        type: result.synced ? "success" : "info",
        timeout: 0,
        data: { autoDismiss: result.synced },
      });
      setNotice(
        result.synced ? "更改已同步。" : "更改已保存，尚未同步到 Agent。",
      );
      await refresh();
    } catch (caught) {
      setError(message(caught));
      toast.add({
        title: pluginOperationMessage(message(caught)),
        type: "error",
        timeout: 0,
      });
      await refresh();
    } finally {
      setBusy(false);
    }
  };
  const openSkill = async (
    pack: LocalPackageView,
    skillId: string,
    name: string,
  ) => {
    const currentEpoch = ++previewEpoch.current;
    const key = {
      scope: runtime?.scope ?? "standalone",
      source: pack.source,
      packageId: pack.packageId,
      revision: pack.revision,
      digest: pack.digest,
      resource: "skillContent" as const,
      identity: skillId,
    };
    const metadata = {
      id: skillId,
      name,
      description:
        pack.skills.find((skill) => skill.skillId === skillId)?.description ??
        "",
    };
    setPreview({ ...metadata, markdown: runtime?.cache.peek<string>(key) });
    try {
      const load = () =>
        client.readSkill(pack.packageId, pack.revision, skillId);
      const markdown = await (runtime ? runtime.cache.read(key, load) : load());
      if (previewEpoch.current === currentEpoch)
        setPreview({ ...metadata, markdown });
    } catch (caught) {
      if (previewEpoch.current === currentEpoch) {
        setPreview({ ...metadata, error: true });
        setError(message(caught));
        toast.add({ title: "无法读取技能内容", type: "error", timeout: 0 });
      }
    }
  };
  const openAvailableSkill = async (
    pack: AvailableSkillPackageView,
    skillId: string,
    name: string,
  ) => {
    const currentEpoch = ++previewEpoch.current;
    const key = {
      scope: runtime?.scope ?? "standalone",
      source: "official",
      packageId: pack.packageId,
      revision: null,
      digest: pack.digest,
      resource: "skillContent" as const,
      identity: skillId,
    };
    const metadata = {
      id: skillId,
      name,
      description:
        pack.skills.find((skill) => skill.skillId === skillId)?.description ??
        "",
    };
    setPreview({ ...metadata, markdown: runtime?.cache.peek<string>(key) });
    try {
      const load = () =>
        client.previewAvailable(pack.packageId, pack.digest, skillId);
      const markdown = await (runtime ? runtime.cache.read(key, load) : load());
      if (previewEpoch.current === currentEpoch)
        setPreview({ ...metadata, markdown });
    } catch (caught) {
      if (previewEpoch.current === currentEpoch) {
        setPreview({ ...metadata, error: true });
        setError(message(caught));
        toast.add({ title: "无法读取技能内容", type: "error", timeout: 0 });
      }
    }
  };
  const uninstall = async (pack: LocalPackageView) => {
    if (busy) return;
    setBusy(true);
    setError(undefined);
    try {
      const result = await client.uninstall(pack.packageId, pack.revision);
      window.dispatchEvent(new Event("package-skills-changed"));
      if (result.removed) {
        setPackages((items) =>
          items.filter((item) => item.packageId !== pack.packageId),
        );
        if (selectedRef.current === pack.packageId) setSelected(undefined);
        setNotice("技能包已卸载。");
        toast.add({
          title: "技能包已卸载",
          type: "success",
          timeout: 0,
          data: { autoDismiss: true },
        });
      } else if (result.package) {
        const pending = result.package;
        setPackages((items) =>
          items.map((item) =>
            item.packageId === pending.packageId ? pending : item,
          ),
        );
        setNotice("等待同步后完成卸载。");
        toast.add({
          title: "卸载结果尚待同步确认",
          type: "warning",
          timeout: 0,
        });
      }
      if (runtimeRefresh) await runtimeRefresh();
    } catch (caught) {
      setError(message(caught));
      toast.add({
        title: pluginOperationMessage(message(caught)),
        type: "error",
        timeout: 0,
      });
      await refresh();
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex h-full min-h-0 flex-col">
      {(current || official) && title ? (
        <CatalogBreadcrumb
          kind="skill"
          title={title}
          onBack={() => {
            previewEpoch.current++;
            setSelected(undefined);
          }}
        />
      ) : categoryPage ? (
        <CatalogBreadcrumb
          kind="skill"
          title={catalogCategoryPresentation(categoryPage).name}
          onBack={() => onNavigateCategory?.(null)}
        />
      ) : null}
      <main className="min-h-0 flex-1 overflow-y-auto p-6 [scrollbar-gutter:stable] lg:p-8">
        <div
          className={`mx-auto max-w-6xl ${current || official ? "space-y-8" : "space-y-6"}`}
        >
          {current ? (
            <>
              <header className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <Boxes
                    className="size-10 rounded-[var(--ds-radius-medium)] bg-muted p-2"
                    aria-hidden="true"
                  />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h1 className="text-heading-medium">{title}</h1>
                      <span className="flex items-center gap-1 text-body-small text-muted-foreground">
                        <span
                          className={`size-1.5 rounded-full ${current.enabled ? "bg-[var(--ds-icon-success)]" : "bg-[var(--ds-icon-subtle)]"}`}
                        />
                        {current.enabled ? "已启用" : "已停用"}
                      </span>
                    </div>
                    <p className="text-body text-muted-foreground">
                      {official?.description ?? current.skills[0]?.description}
                    </p>
                  </div>
                </div>
                {operationPending && selectedOperation ? (
                  <CatalogOperationAction
                    operation={selectedOperation}
                    onCancel={() =>
                      void runtime
                        ?.cancelOperation(selectedOperation.operationId)
                        .catch(() =>
                          toast.add({
                            title: "取消结果尚未确认",
                            type: "error",
                            timeout: 0,
                          }),
                        )
                    }
                  />
                ) : (
                  <div className="flex items-center gap-3">
                    <Switch
                      aria-label="启用技能包"
                      checked={current.enabled}
                      disabled={
                        busy || current.uninstallPending || current.revoked
                      }
                      onCheckedChange={(enabled) =>
                        void change(() =>
                          client.setEnabled(
                            current.packageId,
                            current.revision,
                            enabled,
                          ),
                        )
                      }
                    />
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        render={
                          <Button
                            aria-label="技能包操作"
                            variant="outline"
                            size="icon"
                          />
                        }
                      >
                        <MoreHorizontal />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        {current.source === "local" ? (
                          <DropdownMenuItem
                            disabled={busy || current.uninstallPending}
                            onClick={() => void pick(current)}
                          >
                            <RefreshCw />
                            更新
                          </DropdownMenuItem>
                        ) : (
                          <DropdownMenuItem
                            disabled={
                              busy ||
                              current.uninstallPending ||
                              !official?.installable ||
                              official.version === current.version
                            }
                            onClick={() =>
                              void change(() =>
                                client.updateOfficial(
                                  current.packageId,
                                  current.revision,
                                ),
                              )
                            }
                          >
                            <RefreshCw />
                            更新
                          </DropdownMenuItem>
                        )}
                        <DropdownMenuSeparator />
                        <DropdownMenuItem
                          variant="destructive"
                          disabled={busy}
                          onClick={() => void uninstall(current)}
                        >
                          <Trash2 />
                          {current.uninstallPending ? "继续卸载" : "卸载"}
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </div>
                )}
              </header>
              <PluginOperationProgress operation={selectedOperation} />
              {current.revoked ? (
                <p role="alert">
                  此技能包的签名版本已撤销，无法启用。可更新到可信版本或卸载。
                </p>
              ) : null}
              <section aria-label="概览" className="space-y-3">
                <h2 className="font-medium">概览</h2>
                <Separator />
                <OverviewList description={current.skills[0]?.description} />
              </section>
              <section className="space-y-3">
                <h2 className="font-medium">技能 {current.skills.length}</h2>
                <Separator />
                {current.skills.map((skill) => (
                  <div
                    key={skill.skillId}
                    className="flex items-center gap-3 py-2"
                  >
                    <Button
                      variant="ghost"
                      className="h-auto min-w-0 flex-1 shrink justify-start whitespace-normal text-left"
                      disabled={current.revoked}
                      onClick={() =>
                        void openSkill(current, skill.skillId, skill.name)
                      }
                    >
                      <FileText
                        aria-hidden="true"
                        className="mr-3 size-9 shrink-0 rounded-[var(--ds-radius-small)] bg-muted p-2"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-medium">
                          {skill.name}
                        </span>
                        <span className="block truncate text-body text-muted-foreground">
                          {skill.description}
                        </span>
                      </span>
                    </Button>
                    <Switch
                      aria-label={`启用 ${skill.name}`}
                      checked={skill.enabled}
                      disabled={busy || !current.enabled || current.revoked}
                      onCheckedChange={(enabled) =>
                        void change(() =>
                          client.setSkillEnabled(
                            current.packageId,
                            current.revision,
                            skill.skillId,
                            enabled,
                          ),
                        )
                      }
                    />
                  </div>
                ))}
              </section>
              {current.version ? (
                <section aria-label="信息" className="space-y-3">
                  <h2 className="font-medium">信息</h2>
                  <Separator />
                  <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-y-3 text-body">
                    <dt className="text-muted-foreground">版本</dt>
                    <dd>{current.version}</dd>
                  </dl>
                </section>
              ) : null}
              {current.uninstallPending && !notice ? (
                <p role="status">卸载尚未完成，请继续卸载。</p>
              ) : null}
            </>
          ) : official ? (
            <>
              <header className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <Boxes
                    className="size-10 rounded-[var(--ds-radius-medium)] bg-muted p-2"
                    aria-hidden="true"
                  />
                  <div>
                    <h1 className="text-heading-medium">{official.name}</h1>
                    <p className="text-body text-muted-foreground">
                      {official.description}
                    </p>
                  </div>
                </div>
                {operationPending && selectedOperation ? (
                  <CatalogOperationAction
                    operation={selectedOperation}
                    onCancel={() =>
                      void runtime
                        ?.cancelOperation(selectedOperation.operationId)
                        .catch(() =>
                          toast.add({
                            title: "取消结果尚未确认",
                            type: "error",
                            timeout: 0,
                          }),
                        )
                    }
                  />
                ) : (
                  <Button
                    disabled={busy || !official.installable}
                    onClick={() =>
                      void change(() =>
                        client.installOfficial(official.packageId),
                      )
                    }
                  >
                    <Plus data-icon="inline-start" />
                    安装
                  </Button>
                )}
              </header>
              <PluginOperationProgress operation={selectedOperation} />
              <section aria-label="概览" className="space-y-3">
                <h2 className="font-medium">概览</h2>
                <Separator />
                <OverviewList description={official.description} />
              </section>
              <section className="space-y-3">
                <h2 className="font-medium">技能 {official.skills.length}</h2>
                <Separator />
                {official.skills.map((skill) => (
                  <Button
                    key={skill.skillId}
                    variant="ghost"
                    className="h-auto w-full min-w-0 justify-start whitespace-normal text-left"
                    onClick={() =>
                      void openAvailableSkill(
                        official,
                        skill.skillId,
                        skill.name,
                      )
                    }
                  >
                    <FileText
                      aria-hidden="true"
                      className="mr-3 size-9 shrink-0 rounded-[var(--ds-radius-small)] bg-muted p-2"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">
                        {skill.name}
                      </span>
                      <span className="block truncate text-body text-muted-foreground">
                        {skill.description}
                      </span>
                    </span>
                  </Button>
                ))}
              </section>
              {official.version ? (
                <section aria-label="信息" className="space-y-3">
                  <h2 className="font-medium">信息</h2>
                  <Separator />
                  <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-y-3 text-body">
                    <dt className="text-muted-foreground">版本</dt>
                    <dd>{official.version}</dd>
                  </dl>
                </section>
              ) : null}
            </>
          ) : (
            <>
              <CatalogHeader
                kind="skill"
                view={filter === "installed" ? "installed" : "discover"}
                search={search}
                category={categoryFilter}
                categories={categories}
                categoryPage={categoryPage}
                onSearch={setSearch}
                onCategoryChange={setCategoryFilter}
                onViewChange={(value) => {
                  setFilter(value === "installed" ? "installed" : "all");
                  onViewChange?.(value);
                }}
                onKindChange={(kind) => onNavigateKind?.(kind)}
                onUpload={() => void pick()}
                onRefresh={() => void refresh()}
                refreshing={busy}
              />
              {process.env.NODE_ENV !== "production" &&
              process.env.NEXT_PUBLIC_SKILL_E2E_FIXTURE === "1" ? (
                <p
                  role="note"
                  className="rounded-[var(--ds-radius-small)] border border-dashed p-3 text-body"
                >
                  SKILL_E2E_FIXTURE_ONLY：确定性浏览器夹具不会执行原生安装、凭据或
                  Agent 操作。
                </p>
              ) : null}
              <section className="space-y-4" aria-label="技能目录内容">
                {runtime?.skillsPhase === "loading" ? (
                  <CatalogSkeleton
                    variant={categoryPage ? "category" : "list"}
                  />
                ) : null}
                {!categoryPage && selectedCategory ? (
                  <CatalogCategoryHeading
                    id={selectedCategory}
                    onOpen={() => onNavigateCategory?.(selectedCategory)}
                  />
                ) : null}
                {!categoryPage && !selectedCategory
                  ? categories.map((id) => (
                      <CatalogCategoryHeading
                        key={id}
                        id={id}
                        onOpen={() => onNavigateCategory?.(id)}
                      />
                    ))
                  : null}
                <div className="grid gap-3 md:grid-cols-2">
                  {buildCatalogEntries([], available, packages)
                    .filter(
                      (entry) =>
                        entry.kind === "skill" &&
                        (filter !== "installed" || entry.installed) &&
                        (!selectedCategory ||
                          getCatalogCategory(entry) === selectedCategory) &&
                        matches(
                          `${catalogEntryTitle(entry)} ${catalogEntryDescription(entry)}`,
                        ),
                    )
                    .map((entry) => {
                      const id = catalogEntryId(entry);
                      return (
                        <CatalogCard
                          key={id}
                          entry={entry}
                          operation={runtime?.operations[id] ?? null}
                          busy={runtime ? !!runtime.quickActions[id] : busy}
                          onOpen={() => setSelected(id)}
                          onInstall={() => {
                            if (!runtime) {
                              void change(() => client.installOfficial(id));
                              return;
                            }
                            void runtime
                              .runQuickAction(id, async () => {
                                await runtime.registerSkillOperation(
                                  await client.installOfficial(id),
                                );
                              })
                              .catch(() =>
                                toast.add({
                                  title: "安装请求未完成，请检查状态",
                                  type: "error",
                                  timeout: 0,
                                }),
                              );
                          }}
                          onCancel={() => {
                            const operation = runtime?.operations[id];
                            if (operation)
                              void runtime
                                ?.cancelOperation(operation.operationId)
                                .catch(() =>
                                  toast.add({
                                    title: "取消结果尚未确认，请检查状态",
                                    type: "error",
                                    timeout: 0,
                                  }),
                                );
                          }}
                          onUninstall={() => {
                            if (entry.kind !== "skill" || !entry.installed)
                              return;
                            const installed = entry.installed;
                            const remove = async () => {
                              try {
                                const result = await client.uninstall(
                                  id,
                                  installed.revision,
                                );
                                if (!result.removed)
                                  throw { category: "resultUnknown" };
                                if (selected === id) setSelected(undefined);
                              } finally {
                                await refresh();
                              }
                            };
                            if (runtime)
                              void runtime
                                .runQuickAction(id, () =>
                                  runtime.feedback("卸载技能", remove),
                                )
                                .catch(() => undefined);
                            else
                              void remove().catch((caught) =>
                                setError(message(caught)),
                              );
                          }}
                        />
                      );
                    })}
                </div>
                {marketError ? (
                  <p role="status">
                    官方技能目录不可用。{pluginOperationMessage(marketError)}
                  </p>
                ) : null}
              </section>
            </>
          )}
          {notice ? (
            <p role="status" className="text-body text-muted-foreground">
              {notice}
            </p>
          ) : null}
          {error ? <p role="alert">{pluginOperationMessage(error)}</p> : null}
          <Dialog
            open={!!candidate}
            onOpenChange={(open) => {
              if (!open) void cancel();
            }}
          >
            <DialogContent className="max-h-[85vh] overflow-y-auto">
              <DialogHeader>
                <DialogTitle>确认信任技能包</DialogTitle>
                <DialogDescription>
                  请先查看包内技能。确认后将整个包作为可信内容导入。
                </DialogDescription>
              </DialogHeader>
              {candidate?.value.skills.map((skill) => (
                <Button
                  key={skill.skillId}
                  variant="ghost"
                  className="justify-start"
                  onClick={() => void showCandidateSkill(skill.skillId)}
                >
                  预览 {skill.name}
                </Button>
              ))}
              {candidatePreview ? (
                <SkillMarkdown markdown={candidatePreview.markdown} />
              ) : null}
              <DialogFooter>
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => void cancel()}
                >
                  取消
                </Button>
                <Button disabled={busy} onClick={() => void confirm()}>
                  确认信任并导入
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
          <SkillPreviewDialog
            open={!!preview}
            onOpenChange={(open) => {
              if (!open) {
                previewEpoch.current++;
                setPreview(undefined);
              }
            }}
            title={preview?.name ?? ""}
            name={preview?.id ?? ""}
            description={preview?.description}
            markdown={preview?.markdown}
            error={preview?.error}
            controlError={!!error}
            control={
              preview &&
              current &&
              current.skills.some((skill) => skill.skillId === preview.id) ? (
                <Switch
                  aria-label={`启用 ${preview.name}`}
                  checked={
                    current.skills.find((skill) => skill.skillId === preview.id)
                      ?.enabled ?? false
                  }
                  disabled={busy || !current.enabled || current.revoked}
                  onCheckedChange={(enabled) =>
                    void change(() =>
                      client.setSkillEnabled(
                        current.packageId,
                        current.revision,
                        preview.id,
                        enabled,
                      ),
                    )
                  }
                />
              ) : undefined
            }
          />
        </div>
      </main>
    </div>
  );
}
