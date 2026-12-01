"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeftIcon,
  FolderOpenIcon,
  LibraryBigIcon,
  ListFilterIcon,
  WorkflowIcon,
  Settings2Icon,
  SearchIcon,
  MoreHorizontalIcon,
  PencilIcon,
  Trash2Icon,
} from "lucide-react";
import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import "./library-file-layout.css";
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
} from "@/components/ui/tooltip";
import { KnowledgeList } from "./catalog/knowledge-list";
import { KnowledgeFormDialog } from "./catalog/knowledge-form-dialog";
import { KnowledgeEmptyState } from "./catalog/knowledge-empty-state";
import { KnowledgeHeader } from "./detail/knowledge-header";
import { DocumentTable } from "./detail/document-table";
import { notifyDocumentDeletion } from "./detail/document-deletions";
import { SourceDialog } from "./ingestion/source-dialog";
import { DeleteDialog } from "./shared/delete-dialog";
import { DocumentReader } from "./reader/document-reader";
import { ReferenceReader } from "./reader/reference-reader";
import { KnowledgeSearchPanel } from "./detail/knowledge-search-panel";
import { KnowledgeSettings } from "./detail/knowledge-settings";
import { DocumentProcessingDialog } from "./detail/document-processing-dialog";
import { KnowledgeArtifacts } from "./artifacts/knowledge-artifacts";
import {
  knowledgeReferenceUrl,
  parseKnowledgeLocations,
} from "./shared/source-location";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { KnowledgeSearchHit } from "@/features/knowledge/knowledge-search-client";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select";
import {
  InputGroup,
  InputGroupInput,
  InputGroupAddon,
} from "@/components/ui/input-group";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import { useKnowledgeCatalog } from "@/features/knowledge/hooks/use-knowledge-catalog";
import { useKnowledgeDetail } from "@/features/knowledge/hooks/use-knowledge-detail";
import { useKnowledgeIngestions } from "@/features/knowledge/hooks/use-knowledge-ingestions";
import { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import {
  assertKnowledgeId,
  type KnowledgeIngestion,
  type KnowledgeIngestionPolicy,
} from "@/features/knowledge/knowledge-contract";
import {
  pickKnowledgeFiles,
  saveKnowledgeDocument,
} from "@/features/knowledge/desktop-client";

function valid(value: string | null) {
  try {
    return value ? assertKnowledgeId(value) : null;
  } catch {
    return null;
  }
}
class PartialOperation extends Error {
  constructor(readonly count: number) {
    super("Partial operation");
  }
}
export function KnowledgePage() {
  return <KnowledgeContent />;
}
function KnowledgeContent() {
  const router = useRouter(),
    parameters = useSearchParams(),
    api = useApiServerRuntime();
  const catalog = useKnowledgeCatalog();
  const baseId = valid(parameters.get("base"));
  const detail = useKnowledgeDetail(baseId);
  const documentId = valid(parameters.get("document"));
  const versionId = valid(parameters.get("version"));
  const locations = parameters.get("locations");
  const sourceBlockId = valid(parameters.get("block"));
  const requestedView = parameters.get("view");
  const view = ["search", "diagnostics", "artifacts", "settings"].includes(
    requestedView ?? "",
  )
    ? requestedView
    : null;
  const connection = api.state.phase === "ready" ? api.state.connection : null;
  const client = useMemo(
    () => (connection ? new KnowledgeClient(connection) : null),
    [connection],
  );
  const [search, setSearch] = useState(""),
    [sort, setSort] = useState("manual");
  const [rename, setRename] = useState<string | null>(null),
    [remove, setRemove] = useState<string | null>(null);
  const [policy, setPolicy] = useState<{
    client: KnowledgeClient;
    value: KnowledgeIngestionPolicy;
  } | null>(null);
  const [intake, setIntake] = useState<readonly KnowledgeIngestion[]>([]);
  const [processing, setProcessing] = useState<{
    ids: string[];
    kind: "metadata" | "chunking";
  }>();
  const [reprocess, setReprocess] = useState<string[]>([]);
  const [reprocessing, setReprocessing] = useState(false);
  const ingestions = useKnowledgeIngestions({
    knowledgeBaseId: baseId,
    ingestions: intake,
    enabled: !!client,
    refreshCatalog: catalog.reload,
    refreshDetail: detail.reload,
  });
  const viewport = useRef<HTMLDivElement | null>(null),
    scroll = useRef(0);
  useEffect(() => {
    if (!client) return;
    const controller = new AbortController();
    void client
      .getIngestionPolicy({ signal: controller.signal })
      .then((value) => {
        if (!controller.signal.aborted) setPolicy({ client, value });
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [client]);
  useEffect(() => {
    if (!baseId && viewport.current)
      viewport.current.scrollTop = scroll.current;
  }, [baseId]);
  const deletionMonitor = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    deletionMonitor.current = controller;
    return () => controller.abort();
  }, [client]);

  const feedback = useCallback(
    async (
      label: string,
      action: () => Promise<void | boolean>,
      successTitle?: string,
    ) => {
      const id = crypto.randomUUID();
      toast.add({ id, title: `${label}中…`, type: "loading", timeout: 0 });
      try {
        const completed = await action();
        toast.update(id, {
          title:
            completed === false ? "已取消" : (successTitle ?? `${label}成功`),
          type: completed === false ? "info" : "success",
          timeout: undefined,
        });
      } catch (error) {
        toast.update(id, {
          title:
            error instanceof PartialOperation
              ? `部分操作未完成：${error.count} 项`
              : `${label}失败，请重试`,
          type: error instanceof PartialOperation ? "warning" : "error",
          timeout: 0,
        });
        throw error;
      }
    },
    [],
  );
  function trackDeletion(ids: string[]) {
    const signal = deletionMonitor.current?.signal;
    if (client && baseId && signal)
      void notifyDocumentDeletion({
        client,
        baseId,
        documentIds: new Set(ids),
        signal,
        onRetry: deleteDocument,
      });
  }

  function deleteDocument(id: string): Promise<void> {
    return feedback(
      "删除文档",
      async () => {
        const result = await detail.deleteDocument(id);
        trackDeletion([id]);
        if (result.state === "delete_failed")
          throw new Error("Deletion incomplete");
      },
      "删除请求已受理",
    );
  }

  const base = detail.base?.id === baseId ? detail.base : null;
  const detailTimedOut = detail.error?.category === "requestTimeout";
  const selectedDocument = base?.documents.find(
    (item) => item.id === documentId,
  );
  const bases = catalog.bases
    .filter((base) =>
      base.name.toLocaleLowerCase().includes(search.toLocaleLowerCase()),
    )
    .slice()
    .sort((a, b) =>
      sort === "name"
        ? a.name.localeCompare(b.name, "zh-CN")
        : sort === "updated"
          ? Date.parse(b.updatedAt) - Date.parse(a.updatedAt)
          : a.sortOrder - b.sortOrder,
    );
  const pending = new Set(detail.pendingById);
  for (const job of ingestions.jobs)
    if (ingestions.pendingById.has(job.id) && job.documentId)
      pending.add(job.documentId);
  const target = catalog.byId.get(rename ?? "");
  const deleted = catalog.byId.get(remove ?? "");
  const menu = base ? (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button size="icon" variant="outline" aria-label="知识库操作" />
        }
      >
        <MoreHorizontalIcon />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuGroup>
          <DropdownMenuItem onClick={() => setRename(base.id)}>
            <PencilIcon />
            重命名
          </DropdownMenuItem>
          <DropdownMenuItem
            variant="destructive"
            onClick={() => setRemove(base.id)}
          >
            <Trash2Icon />
            删除
          </DropdownMenuItem>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  ) : null;
  async function download(document: NonNullable<typeof selectedDocument>) {
    const version =
      document.currentVersionId ??
      (await detail.loadDocument(document.id)).versions[0]?.id;
    if (!baseId || !version) throw new Error("Source unavailable");
    const result = await saveKnowledgeDocument(baseId, document.id, version);
    return result === "saved";
  }
  function openHit(hit: KnowledgeSearchHit) {
    router.push(
      knowledgeReferenceUrl(
        hit.knowledge_base_id,
        hit.document_id,
        hit.canonical_revision_id,
        hit.source_locations ?? [],
      ),
    );
  }
  if (baseId && documentId && versionId && client)
    return (
      <ReferenceReader
        key={`${baseId}/${documentId}/${versionId}/${locations ?? ""}/${sourceBlockId ?? ""}`}
        client={client}
        baseId={baseId}
        documentId={documentId}
        versionId={versionId}
        locations={parseKnowledgeLocations(locations)}
        sourceBlockId={sourceBlockId ?? undefined}
        onBack={() => router.push(`/knowledge?base=${baseId}`)}
      />
    );
  if (!baseId && view === "search")
    return (
      <div className="flex h-full min-h-0 flex-col gap-4 p-6 lg:p-10">
        <KnowledgeHeader
          title="知识库搜索"
          onBack={() => router.push("/knowledge")}
        />
        <KnowledgeSearchPanel onOpen={openHit} />
      </div>
    );
  return (
    <div className="h-full min-h-0 min-w-0 overflow-hidden bg-background">
      {!baseId ? (
        <div
          ref={viewport}
          className="flex h-full flex-col gap-6 overflow-y-auto p-6 lg:p-10"
        >
          <KnowledgeHeader title="知识库">
            <Button
              variant="outline"
              onClick={() => router.push("/knowledge?view=search")}
            >
              搜索正文
            </Button>
            <InputGroup className="w-40 lg:w-60">
              <InputGroupInput
                aria-label="搜索知识库"
                placeholder="搜索知识库…"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
              <InputGroupAddon>
                <SearchIcon />
              </InputGroupAddon>
            </InputGroup>
            <KnowledgeFormDialog
              onSubmit={async (name) =>
                feedback("新建知识库", async () => {
                  await catalog.createBase({ name });
                })
              }
            />
          </KnowledgeHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium">
              全部知识库
              <Badge variant="count">{catalog.bases.length}</Badge>
            </div>
            <Select
              value={sort}
              onValueChange={(value) => {
                if (value) setSort(value);
              }}
            >
              <SelectTrigger
                size="sm"
                className="min-w-30"
                aria-label="知识库排序"
              >
                <SelectValue>
                  {sort === "manual"
                    ? "手动排序"
                    : sort === "updated"
                      ? "按最近更新排序"
                      : "按名称排序"}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectItem value="manual">手动排序</SelectItem>
                  <SelectItem value="updated">按最近更新排序</SelectItem>
                  <SelectItem value="name">按名称排序</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
          </div>
          {catalog.phase === "unavailable" ? (
            <Button variant="outline" onClick={() => void catalog.reload()}>
              读取失败，重试
            </Button>
          ) : catalog.phase === "loading" && !catalog.bases.length ? (
            <Skeleton className="h-40" />
          ) : !catalog.bases.length ? (
            <KnowledgeEmptyState />
          ) : !bases.length ? (
            <KnowledgeEmptyState noMatch />
          ) : (
            <KnowledgeList
              bases={bases}
              manualEnabled={
                sort === "manual" && !search && !!catalog.orderRevision
              }
              onOpen={(id) => {
                scroll.current = viewport.current?.scrollTop ?? 0;
                router.push(`/knowledge?base=${id}`);
              }}
              onRename={setRename}
              onDelete={setRemove}
              onReorder={async (ids) => {
                try {
                  await catalog.reorder(ids);
                } catch (error) {
                  toast.add({
                    title: "排序保存失败",
                    type: "error",
                    timeout: 0,
                  });
                  throw error;
                }
              }}
            />
          )}
        </div>
      ) : base ? (
        <>
          {detail.error ? (
            <div
              role="status"
              className="flex items-center gap-2 px-6 pt-4 text-sm"
            >
              {detailTimedOut ? "刷新超时" : "刷新失败"}
              ，正在显示上次读取的内容。
              <Button
                variant="outline"
                size="sm"
                onClick={() => void detail.reload()}
              >
                重试刷新
              </Button>
            </div>
          ) : null}
          <div
            className={documentId ? "hidden" : "library-layout h-full min-h-0"}
          >
            <nav aria-label="知识库功能" className="library-nav">
              <div className="library-context">
                <Tooltip>
                  <TooltipTrigger
                    render={
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => router.push("/knowledge")}
                      />
                    }
                  >
                    <ArrowLeftIcon data-icon="inline-start" />
                    返回知识库
                  </TooltipTrigger>
                  <TooltipContent side="right">回到知识库列表</TooltipContent>
                </Tooltip>
                <div className="library-summary">
                  <span className="library-mark">
                    <LibraryBigIcon aria-hidden="true" />
                  </span>
                  <div>
                    <h2>{base.name}</h2>
                    <small>{base.documentCount} 个文件</small>
                  </div>
                </div>
                <div className="library-meta">
                  <span>
                    创建于{" "}
                    {new Intl.DateTimeFormat("zh-CN", {
                      year: "numeric",
                      month: "2-digit",
                      day: "2-digit",
                    }).format(new Date(base.createdAt))}
                  </span>
                  {menu}
                </div>
              </div>
              {(
                [
                  ["", "文件列表", FolderOpenIcon],
                  ["diagnostics", "检索诊断", ListFilterIcon],
                  ["artifacts", "编译产物", WorkflowIcon],
                  ["settings", "配置", Settings2Icon],
                ] as const
              ).map(([target, label, Icon]) => (
                <Button
                  key={target}
                  size="sm"
                  className="lg:justify-start"
                  variant={(view ?? "") === target ? "secondary" : "ghost"}
                  aria-current={(view ?? "") === target ? "page" : undefined}
                  onClick={() =>
                    router.push(
                      `/knowledge?base=${base.id}${target ? `&view=${target}` : ""}`,
                    )
                  }
                >
                  <Icon aria-hidden="true" />
                  {label}
                </Button>
              ))}
            </nav>
            <div className="library-content-area min-h-0 min-w-0">
              <div className="library-content-frame">
                {!documentId &&
                client &&
                (view === "diagnostics" ||
                  view === "artifacts" ||
                  view === "settings") ? (
                  <section className="flex h-full min-h-0 flex-col gap-4 overflow-auto p-[18px]">
                    <KnowledgeHeader
                      title={
                        view === "diagnostics"
                          ? "检索诊断"
                          : view === "artifacts"
                            ? "编译产物"
                            : "知识库配置"
                      }
                    />
                    {view === "diagnostics" ? (
                      <KnowledgeSearchPanel
                        key={base.id}
                        baseId={base.id}
                        diagnostics
                        onOpen={openHit}
                      />
                    ) : null}
                    {view === "settings" ? (
                      <KnowledgeSettings
                        key={base.id}
                        client={client}
                        base={base}
                        onChange={detail.reload}
                      />
                    ) : null}
                    {view === "artifacts" ? (
                      <KnowledgeArtifacts
                        key={base.id}
                        client={client}
                        baseId={base.id}
                        onSource={(source) =>
                          router.push(
                            knowledgeReferenceUrl(
                              source.knowledge_base_id,
                              source.document_id,
                              source.canonical_revision_id,
                              source.locations,
                            ),
                          )
                        }
                      />
                    ) : null}
                  </section>
                ) : null}
                <div
                  className={
                    documentId || view ? "hidden" : "library-file-area"
                  }
                >
                  <DocumentTable
                    title="文件列表"
                    documents={base.documents.map((document) => ({
                      ...document,
                      latestIngestion:
                        ingestions.jobs
                          .filter((job) => job.documentId === document.id)
                          .sort(
                            (a, b) =>
                              Date.parse(b.updatedAt) - Date.parse(a.updatedAt),
                          )[0] ?? document.latestIngestion,
                    }))}
                    sourceAction={
                      <SourceDialog
                        policy={policy?.client === client ? policy.value : null}
                        disabled={!client || base.state !== "active"}
                        onPickFiles={async () => {
                          const result = await pickKnowledgeFiles(
                            base.id,
                            crypto.randomUUID(),
                          );
                          if (result.outcome === "accepted") {
                            setIntake((previous) => [
                              ...previous,
                              ...result.ingestions,
                            ]);
                            ingestions.upsert(result.ingestions);
                            await detail.reload();
                            toast.add({
                              title: "文件已接收，开始处理",
                              type: "info",
                              timeout: undefined,
                            });
                          }
                        }}
                        onAddUrl={async (url) => {
                          if (!client) return;
                          const job = await client.acceptUrlIngestion(base.id, {
                            url,
                            idempotencyKey: crypto.randomUUID(),
                          });
                          ingestions.upsert([job]);
                          await detail.reload();
                          toast.add({
                            title: "来源已接收，开始处理",
                            type: "info",
                            timeout: undefined,
                          });
                        }}
                      />
                    }
                    onOpen={(id) =>
                      router.push(`/knowledge?base=${base.id}&document=${id}`)
                    }
                    onPatch={(id, command) =>
                      feedback(
                        command.displayName ? "重命名" : "更新启用状态",
                        async () => {
                          await detail.patchDocument(id, command);
                        },
                      )
                    }
                    onDelete={deleteDocument}
                    onDownload={(document) =>
                      feedback("下载", () => download(document))
                    }
                    onBatch={(command) =>
                      feedback(
                        "批量操作",
                        async () => {
                          const result = await detail.batchDocuments(command);
                          if (command.action === "delete")
                            trackDeletion(
                              (result.items ?? [])
                                .filter((item) => item.state === "applied")
                                .map((item) => item.targetId),
                            );
                          if (command.action === "download")
                            for (const item of result.items ?? []) {
                              if (item.state === "applied") {
                                const document = base.documents.find(
                                  (document) => document.id === item.targetId,
                                );
                                if (document) await download(document);
                              }
                            }
                          if (result.state !== "applied") {
                            throw new PartialOperation(
                              (result.items ?? []).filter(
                                (item) =>
                                  item.state === "failed" ||
                                  item.state === "conflict",
                              ).length,
                            );
                          }
                        },
                        command.action === "delete"
                          ? "删除请求已受理"
                          : undefined,
                      )
                    }
                    onInfo={detail.loadInfo}
                    onProcessing={
                      client
                        ? (ids, kind) => setProcessing({ ids, kind })
                        : undefined
                    }
                    onReplace={
                      client
                        ? (id) =>
                            feedback(
                              "替换文件",
                              async () => {
                                const result = await pickKnowledgeFiles(
                                  base.id,
                                  crypto.randomUUID(),
                                  { replaceDocumentId: id },
                                );
                                if (result.outcome !== "accepted") return false;
                                ingestions.upsert(result.ingestions);
                                await detail.reload();
                              },
                              "替换文件已接收",
                            )
                        : undefined
                    }
                    onReprocess={client ? setReprocess : undefined}
                    onCancel={(id) =>
                      feedback("取消处理", async () => {
                        await ingestions.cancel(id);
                        await detail.reload();
                      })
                    }
                    onRetry={(id) =>
                      feedback("重新提交处理", async () => {
                        await ingestions.retry(id);
                        await detail.reload();
                      })
                    }
                    pendingById={pending}
                  />
                </div>
              </div>
            </div>
          </div>
          {processing && client ? (
            <DocumentProcessingDialog
              key={`${base.id}/${processing.kind}/${processing.ids.join(",")}`}
              client={client}
              baseId={base.id}
              documents={processing.ids}
              kind={processing.kind}
              onClose={() => {
                setProcessing(undefined);
                void detail.reload();
              }}
            />
          ) : null}
          {reprocess.length && client ? (
            <Dialog
              open
              onOpenChange={(open) => {
                if (!open && !reprocessing) setReprocess([]);
              }}
            >
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>重新处理所选文档</DialogTitle>
                  <DialogDescription>{`用当前配置重新处理 ${reprocess.length} 篇文档。它们将在处理完成后重新进入搜索。`}</DialogDescription>
                </DialogHeader>
                <DialogFooter>
                  <Button
                    variant="outline"
                    disabled={reprocessing}
                    onClick={() => setReprocess([])}
                  >
                    取消
                  </Button>
                  <Button
                    disabled={reprocessing}
                    onClick={() => {
                      setReprocessing(true);
                      void feedback("提交重新处理", async () => {
                        const jobs = await client.reprocessDocuments(base.id, {
                          documentIds: reprocess,
                        });
                        ingestions.upsert(jobs);
                        setReprocess([]);
                        await detail.reload();
                      })
                        .catch(() => undefined)
                        .finally(() => setReprocessing(false));
                    }}
                  >
                    重新处理
                  </Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          ) : null}
          {documentId ? (
            selectedDocument && client ? (
              <DocumentReader
                key={documentId}
                baseId={base.id}
                document={selectedDocument}
                client={client}
                onBack={() => router.push(`/knowledge?base=${base.id}`)}
              />
            ) : (
              <div className="p-10">
                找不到此文档
                <Button
                  variant="link"
                  onClick={() => router.push(`/knowledge?base=${base.id}`)}
                >
                  返回
                </Button>
              </div>
            )
          ) : null}
        </>
      ) : detail.phase === "unavailable" ? (
        <div className="p-10">
          {detailTimedOut ? <p role="status">知识库读取超时。</p> : null}
          <Button onClick={() => void detail.reload()}>读取失败，重试</Button>
          <Button variant="link" onClick={() => router.push("/knowledge")}>
            返回
          </Button>
        </div>
      ) : (
        <Skeleton className="m-8 h-40" />
      )}
      {target ? (
        <KnowledgeFormDialog
          key={target.id}
          mode="rename"
          initialName={target.name}
          draftId={target.id}
          open
          onOpenChange={(open) => {
            if (!open) setRename(null);
          }}
          onSubmit={(name) =>
            feedback("重命名", async () => {
              await catalog.patchBase(target.id, { name });
              await detail.reload();
            })
          }
        />
      ) : null}
      <DeleteDialog
        label="删除知识库"
        description={`确定删除“${deleted?.name ?? ""}”及其中的文档、解析产物和索引？此操作无法撤销。`}
        open={!!remove}
        onOpenChange={(open) => {
          if (!open) setRemove(null);
        }}
        onDelete={() =>
          feedback("删除知识库", async () => {
            if (!remove) return;
            const result = await catalog.deleteBase(remove);
            if (result.state !== "deleted")
              throw new Error("Deletion incomplete");
            if (baseId === remove) router.push("/knowledge");
          })
        }
      />
    </div>
  );
}
