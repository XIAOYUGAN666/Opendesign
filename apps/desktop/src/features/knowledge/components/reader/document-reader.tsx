"use client";
import { useState, useRef, useEffect, type ReactNode } from "react";
import { PlusIcon, SearchIcon } from "lucide-react";
import { KnowledgeHeader } from "@/features/knowledge/components/detail/knowledge-header";
import { FileTypeIcon } from "@/features/knowledge/components/shared/file-type-icon";
import {
  KnowledgeFilter,
  type KnowledgeFilterValue,
} from "@/features/knowledge/components/shared/knowledge-filter";
import { DeleteDialog } from "@/features/knowledge/components/shared/delete-dialog";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupInput,
  InputGroupAddon,
} from "@/components/ui/input-group";
import { toast } from "@/components/ui/toast";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { useKnowledgeChunks } from "@/features/knowledge/hooks/use-knowledge-chunks";
import { saveKnowledgeDocument } from "@/features/knowledge/desktop-client";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeDocumentSummary,
  KnowledgeChunkQuery,
  KnowledgeChunkView,
  KnowledgeChunkContent,
  KnowledgeChunkMutationCommand,
} from "@/features/knowledge/knowledge-contract";
import { DEFAULT_KNOWLEDGE_CHUNK_PAGE_SIZE } from "@/features/knowledge/knowledge-contract";
import { SourcePreview } from "./source-preview";
import { StructuredSourcePreview } from "./structured-source-preview";
import { ReaderControls } from "./reader-navigation";
import { ChunkList } from "./chunk-list";
import { ChunkEditorDialog } from "./chunk-editor-dialog";
import { KIND_LABELS } from "./chunk-content";
import { DocumentArtifacts } from "@/features/knowledge/components/artifacts/document-artifacts";
import { pageLinks } from "@/features/knowledge/components/shared/source-location";

export function DocumentReader({
  client,
  baseId,
  document,
  onBack,
  fixedVersion,
  initialLocations = [],
  sourceBlockId,
}: {
  client: KnowledgeClient;
  baseId: string;
  document: Pick<
    KnowledgeDocumentSummary,
    "id" | "displayName" | "sourceMimeType" | "currentVersionId"
  >;
  onBack: () => void;
  fixedVersion?: string;
  initialLocations?: KnowledgeChunkView["location"][];
  sourceBlockId?: string;
}) {
  const [query, setQuery] = useState<KnowledgeChunkQuery>({
      page: 1,
      pageSize: DEFAULT_KNOWLEDGE_CHUNK_PAGE_SIZE,
      versionId: fixedVersion,
    }),
    [filter, setFilter] = useState<KnowledgeFilterValue>({}),
    [compact, setCompact] = useState(false),
    [links, setLinks] = useState<
      NonNullable<KnowledgeChunkView["sourceLinks"]>
    >(() => pageLinks(initialLocations));
  const [locations, setLocations] = useState(initialLocations);
  const [previewMode, setPreviewMode] = useState<
    "source" | "block" | "artifacts"
  >(sourceBlockId ? "block" : "source");
  const chunks = useKnowledgeChunks(baseId, document.id, query, { client });
  const [editor, setEditor] = useState<{
      chunk?: KnowledgeChunkView;
      content?: KnowledgeChunkContent;
    } | null>(null),
    [remove, setRemove] = useState<KnowledgeChunkView[]>([]);
  const pendingDelete = useRef<{
    resolve: () => void;
    reject: (error: Error) => void;
  } | null>(null);
  useEffect(
    () => () => {
      pendingDelete.current?.reject(new Error("View closed"));
    },
    [],
  );
  const page = chunks.page,
    versionId = fixedVersion ?? page?.versionId ?? document.currentVersionId;
  async function mutate(command: KnowledgeChunkMutationCommand) {
    const id = crypto.randomUUID();
    let settled = false;
    toast.add({ id, title: "正在更新分块…", type: "loading", timeout: 0 });
    try {
      const result = await chunks.mutate(command);
      if (result.state !== "applied") {
        settled = true;
        toast.update(id, {
          title:
            result.state === "partial"
              ? "部分分块更新未完成"
              : "分块更新失败或版本已变化",
          type: "warning",
          timeout: 0,
          data: { operationId: result.operationId },
        });
        throw new Error("Revision not applied");
      }
      toast.update(id, {
        title: "分块更新成功",
        type: "success",
        timeout: undefined,
        data: { operationId: result.operationId },
      });
    } catch (error) {
      if (!settled)
        toast.update(id, {
          title: "分块更新未完成，请重试",
          type: "error",
          timeout: 0,
        });
      throw error;
    }
  }
  const groups = [
    {
      key: "type",
      label: "类型",
      options: Object.entries(KIND_LABELS).map(([value, label]) => ({
        value,
        label,
        count:
          page?.facets.type?.find((facet) => facet.value === value)?.count ?? 0,
      })),
    },
    {
      key: "status",
      label: "状态",
      options: [
        {
          value: "enabled",
          label: "已启用",
          count:
            page?.facets.status?.find((facet) => facet.value === "enabled")
              ?.count ?? 0,
        },
        {
          value: "disabled",
          label: "已禁用",
          count:
            page?.facets.status?.find((facet) => facet.value === "disabled")
              ?.count ?? 0,
        },
      ],
    },
  ];
  if (!versionId)
    return (
      <div className="p-6">
        此文档尚未发布
        <Button variant="link" onClick={onBack}>
          返回
        </Button>
      </div>
    );
  const download = async () => {
    await saveKnowledgeDocument(baseId, document.id, versionId);
  };
  const viewControls = (filter?: ReactNode) => (
    <ReaderControls>
      <ToggleGroup
        aria-label="阅读器视图"
        value={[previewMode]}
        onValueChange={([next]) => {
          if (next === "source" || next === "block" || next === "artifacts")
            setPreviewMode(next);
        }}
        variant="outline"
        size="sm"
      >
        <ToggleGroupItem value="source">原文预览</ToggleGroupItem>
        <ToggleGroupItem value="block">原始分块</ToggleGroupItem>
        <ToggleGroupItem value="artifacts">编译产物</ToggleGroupItem>
      </ToggleGroup>
      {filter}
    </ReaderControls>
  );
  return (
    <div
      className="h-full min-h-0 min-w-0 overflow-x-auto p-4 lg:p-6"
      aria-label="文档详情"
    >
      <ResizablePanelGroup
        orientation="horizontal"
        className="h-full min-h-0 min-w-[960px]"
      >
        <ResizablePanel defaultSize="45%" minSize="26rem">
          <section className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-l-[var(--ds-radius-large)] border border-r-0">
            <div className="flex h-20 shrink-0 items-center gap-2 border-b px-4">
              <div className="min-w-0 flex-1">
                <KnowledgeHeader
                  compact
                  icon={
                    <FileTypeIcon
                      mimeType={document.sourceMimeType}
                      filename={document.displayName}
                    />
                  }
                  title={document.displayName}
                  onBack={onBack}
                />
              </div>
            </div>
            {previewMode !== "artifacts" && viewControls()}
            {previewMode === "source" ? (
              <SourcePreview
                client={client}
                baseId={baseId}
                documentId={document.id}
                versionId={versionId}
                links={links}
                locations={locations}
                onDownload={download}
              />
            ) : previewMode === "block" ? (
              <section
                className="flex min-h-0 flex-1 flex-col"
                aria-label="原始分块"
              >
                <StructuredSourcePreview
                  client={client}
                  baseId={baseId}
                  documentId={document.id}
                  versionId={versionId}
                  focus={(sourceBlockId ? initialLocations : locations)[0]}
                  expectedBlockId={sourceBlockId}
                  onDownload={download}
                />
              </section>
            ) : (
              <DocumentArtifacts
                client={client}
                baseId={baseId}
                documentId={document.id}
                versionId={versionId}
                renderControls={viewControls}
                onSource={(source) => {
                  setLocations(source.locations);
                  setLinks(pageLinks(source.locations));
                  setPreviewMode("source");
                }}
              />
            )}
          </section>
        </ResizablePanel>
        <ResizableHandle
          aria-label="调整原文与分块栏宽度"
          className="cursor-col-resize"
          withHandle
        />
        <ResizablePanel defaultSize="55%" minSize="27rem">
          <section
            className="relative flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-r-[var(--ds-radius-large)] border border-l-0"
            aria-label="分块结果"
          >
            <div className="flex h-20 shrink-0 items-center border-b px-4">
              <KnowledgeHeader compact title="分块结果" count={page?.total}>
                <KnowledgeFilter
                  groups={groups}
                  value={filter}
                  onApply={(value) => {
                    setFilter(value);
                    setQuery((previous) => ({
                      ...previous,
                      page: 1,
                      pointKinds: (value.type ??
                        []) as KnowledgeChunkQuery["pointKinds"],
                      enabled: (value.status ?? []).map(
                        (state) => state === "enabled",
                      ),
                    }));
                  }}
                />
                <InputGroup className="w-28 min-[1400px]:w-48">
                  <InputGroupInput
                    aria-label="搜索分块"
                    placeholder="搜索分块…"
                    value={query.search ?? ""}
                    onChange={(event) =>
                      setQuery((previous) => ({
                        ...previous,
                        page: 1,
                        search: event.target.value,
                      }))
                    }
                  />
                  <InputGroupAddon>
                    <SearchIcon />
                  </InputGroupAddon>
                </InputGroup>
                {!fixedVersion ? (
                  <Button onClick={() => setEditor({})}>
                    <PlusIcon />
                    新增分块
                  </Button>
                ) : null}
              </KnowledgeHeader>
            </div>
            {page ? (
              <ChunkList
                client={client}
                baseId={baseId}
                documentId={document.id}
                page={page}
                readOnly={!!fixedVersion}
                locateStructured
                selectionScope={JSON.stringify([
                  query.search ?? "",
                  query.pointKinds ?? [],
                  query.enabled ?? [],
                ])}
                compact={compact}
                setCompact={setCompact}
                pendingById={chunks.pendingById}
                onPage={(value) =>
                  setQuery((previous) => ({ ...previous, page: value }))
                }
                onPageSize={(value) =>
                  setQuery((previous) => ({
                    ...previous,
                    page: 1,
                    pageSize: value,
                  }))
                }
                onLocate={(row) => {
                  setLocations([row.location]);
                  setLinks(
                    row.sourceLinks?.length
                      ? row.sourceLinks
                      : pageLinks([row.location]),
                  );
                  setPreviewMode("source");
                  if (
                    (row.sourceLinks ?? []).some(
                      (link) =>
                        link.pageIndex !== null &&
                        link.pageIndex !== undefined &&
                        !link.bbox,
                    )
                  )
                    toast.add({
                      title: "已定位对应页，缺少精确区域坐标",
                      type: "info",
                      timeout: undefined,
                    });
                }}
                onEdit={(chunk, content) => setEditor({ chunk, content })}
                onDelete={(row) => setRemove([row])}
                onToggle={(row) =>
                  mutate({
                    action: row.enabled ? "disable" : "enable",
                    targets: [
                      { chunkId: row.chunkId, expectedRevision: row.revision },
                    ],
                  })
                }
                onBatch={async (action, rows) => {
                  if (action === "delete") {
                    setRemove(rows);
                    return new Promise<void>((resolve, reject) => {
                      pendingDelete.current = { resolve, reject };
                    });
                  }
                  await mutate({
                    action,
                    targets: rows.map((row) => ({
                      chunkId: row.chunkId,
                      expectedRevision: row.revision,
                    })),
                  });
                }}
              />
            ) : chunks.phase === "unavailable" ? (
              <Button variant="outline" onClick={() => void chunks.reload()}>
                读取失败，重试
              </Button>
            ) : (
              <Skeleton className="m-5 h-56" />
            )}
          </section>
        </ResizablePanel>
        {editor ? (
          <ChunkEditorDialog
            key={editor.chunk?.chunkId ?? "new"}
            client={client}
            baseId={baseId}
            documentId={document.id}
            versionId={versionId}
            {...editor}
            onClose={() => setEditor(null)}
            onSubmit={mutate}
          />
        ) : null}
        <DeleteDialog
          label="删除分块"
          description={`确定删除所选的 ${remove.length} 个分块？此操作无法撤销。`}
          open={!!remove.length}
          onOpenChange={(open) => {
            if (!open) {
              pendingDelete.current?.reject(new Error("Cancelled"));
              pendingDelete.current = null;
              setRemove([]);
            }
          }}
          onDelete={async () => {
            await mutate({
              action: "delete",
              targets: remove.map((row) => ({
                chunkId: row.chunkId,
                expectedRevision: row.revision,
              })),
            });
            pendingDelete.current?.resolve();
            pendingDelete.current = null;
          }}
        />
      </ResizablePanelGroup>
    </div>
  );
}
