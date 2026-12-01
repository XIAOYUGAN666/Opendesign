"use client";
import { useId, useState, type ReactNode } from "react";
import {
  ArrowUpDownIcon,
  ArrowUpIcon,
  ArrowDownIcon,
  SearchIcon,
  MoreHorizontalIcon,
  PencilIcon,
  DownloadIcon,
  Trash2Icon,
  EyeIcon,
  CircleCheckIcon,
  CircleXIcon,
} from "lucide-react";
import { KnowledgeHeader } from "./knowledge-header";
import { DocumentInfoDialog } from "./document-info-dialog";
import { chunkTemplateNames } from "./knowledge-settings";
import {
  KnowledgeStatusBadge,
  knowledgeStatusLabel,
} from "@/features/knowledge/components/shared/status-badge";
import { DeleteDialog } from "@/features/knowledge/components/shared/delete-dialog";
import {
  KnowledgeFilter,
  type KnowledgeFilterValue,
} from "@/features/knowledge/components/shared/knowledge-filter";
import {
  FileTypeIcon,
  fileIconFamily,
} from "@/features/knowledge/components/shared/file-type-icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Checkbox } from "@/components/ui/checkbox";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  InputGroup,
  InputGroupInput,
  InputGroupAddon,
} from "@/components/ui/input-group";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Field, FieldLabel, FieldError } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import type {
  KnowledgeDocumentSummary,
  KnowledgeDocumentPatch,
  KnowledgeDocumentBatchCommand,
  KnowledgeDocumentInfo,
} from "@/features/knowledge/knowledge-contract";

type Doc = KnowledgeDocumentSummary;
function statusOf(document: Doc) {
  return document.latestIngestion?.stage ?? document.state;
}
const typeLabels: Record<string, string> = {
  pdf: "PDF",
  word: "Word",
  excel: "Excel",
  powerpoint: "PowerPoint",
  image: "图片",
  html: "网页",
  default: "文件",
};
const date = (value: string) =>
  new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(new Date(value));

export function DocumentTable({
  title,
  documents,
  sourceAction,
  onOpen,
  onPatch,
  onDelete,
  onDownload,
  onBatch,
  onInfo,
  onCancel,
  onRetry,
  onProcessing,
  onReplace,
  onReprocess,
  pendingById = new Set(),
}: {
  title: string;
  documents: readonly Doc[];
  sourceAction: ReactNode;
  onOpen: (id: string) => void;
  onPatch: (id: string, command: KnowledgeDocumentPatch) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onDownload: (document: Doc) => Promise<void>;
  onBatch: (command: KnowledgeDocumentBatchCommand) => Promise<void>;
  onInfo: (id: string, signal?: AbortSignal) => Promise<KnowledgeDocumentInfo>;
  onCancel: (jobId: string) => Promise<void>;
  onRetry: (jobId: string) => Promise<void>;
  onProcessing?: (ids: string[], kind: "metadata" | "chunking") => void;
  onReplace?: (id: string) => Promise<void>;
  onReprocess?: (ids: string[]) => void;
  pendingById?: ReadonlySet<string>;
}) {
  const [search, setSearch] = useState(""),
    [filter, setFilter] = useState<KnowledgeFilterValue>({}),
    [selected, setSelected] = useState(new Set<string>());
  const [sort, setSort] = useState<{
    field: "displayName" | "createdAt" | "updatedAt";
    direction: 1 | -1;
  }>({ field: "updatedAt", direction: -1 });
  const [rename, setRename] = useState<Doc | null>(null),
    [remove, setRemove] = useState<Doc | null>(null),
    [info, setInfo] = useState<string | null>(null),
    [deleteBatch, setDeleteBatch] = useState(false);
  const family = (doc: Doc) =>
    fileIconFamily(doc.sourceMimeType, doc.displayName);
  const matchingSearch = documents.filter((doc) =>
    doc.displayName.toLocaleLowerCase().includes(search.toLocaleLowerCase()),
  );
  const typeAllowed = (doc: Doc) =>
    !filter.type?.length || filter.type.includes(family(doc));
  const stateAllowed = (doc: Doc) =>
    !filter.status?.length || filter.status.includes(statusOf(doc));
  const groups = [
    {
      key: "type",
      label: "文件类型",
      options: [...new Set(documents.map(family))].map((value) => ({
        value,
        label: typeLabels[value],
        count: matchingSearch.filter(
          (doc) => family(doc) === value && stateAllowed(doc),
        ).length,
      })),
    },
    {
      key: "status",
      label: "状态",
      options: [...new Set(documents.map(statusOf))].map((value) => ({
        value,
        label: knowledgeStatusLabel(value),
        count: matchingSearch.filter(
          (doc) => statusOf(doc) === value && typeAllowed(doc),
        ).length,
      })),
    },
  ];
  const rows = matchingSearch
    .filter((doc) => typeAllowed(doc) && stateAllowed(doc))
    .sort(
      (a, b) =>
        (sort.field === "displayName"
          ? a.displayName.localeCompare(b.displayName, "zh-CN")
          : Date.parse(a[sort.field]) - Date.parse(b[sort.field])) *
        sort.direction,
    );
  const selectedDocuments = documents.filter((doc) => selected.has(doc.id));
  const selectionBusy = selectedDocuments.some((doc) =>
    pendingById.has(doc.id),
  );
  const allSelected =
    rows.length > 0 && rows.every((doc) => selected.has(doc.id));
  function select(id: string, checked: boolean) {
    setSelected((previous) => {
      const next = new Set(previous);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }
  function sortHeader(field: typeof sort.field, label: string) {
    const active = sort.field === field;
    const Icon = active
      ? sort.direction === 1
        ? ArrowUpIcon
        : ArrowDownIcon
      : ArrowUpDownIcon;
    return (
      <Button
        variant="ghost"
        size="sm"
        onClick={() =>
          setSort({ field, direction: active && sort.direction === 1 ? -1 : 1 })
        }
      >
        {label}
        <Icon data-icon="inline-end" />
      </Button>
    );
  }
  async function batch(action: KnowledgeDocumentBatchCommand["action"]) {
    const targets = selectedDocuments.map((doc) => ({
      documentId: doc.id,
      expectedRevision: doc.revision,
    }));
    if (!targets.length) return;
    await onBatch({ action, targets });
    setSelected((previous) => {
      const next = new Set(previous);
      targets.forEach((target) => next.delete(target.documentId));
      return next;
    });
  }
  return (
    <section
      aria-label="库内文档"
      className="library-table-panel relative flex h-full min-h-0 min-w-0 flex-col"
    >
      <KnowledgeHeader title={title}>
        <KnowledgeFilter groups={groups} value={filter} onApply={setFilter} />
        <InputGroup className="w-40 lg:w-60">
          <InputGroupInput
            aria-label="搜索库内文档"
            placeholder="搜索库内文档…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <InputGroupAddon>
            <SearchIcon />
          </InputGroupAddon>
        </InputGroup>
        {sourceAction}
      </KnowledgeHeader>
      <div className="library-table-scroll min-h-0 flex-1 overflow-auto">
        <Table className="library-document-table table-fixed">
          <colgroup>
            {[
              "select",
              "filename",
              "source",
              "count",
              "template",
              "stage",
              "created",
              "updated",
              "actions",
            ].map((c) => (
              <col key={c} className={"col-" + c} />
            ))}
          </colgroup>
          <TableHeader>
            <TableRow>
              <TableHead>
                <Checkbox
                  aria-label="选择所有文档"
                  checked={allSelected}
                  indeterminate={
                    !allSelected && rows.some((doc) => selected.has(doc.id))
                  }
                  onCheckedChange={(checked) =>
                    setSelected((previous) => {
                      const next = new Set(previous);
                      rows.forEach((doc) => {
                        if (checked) next.add(doc.id);
                        else next.delete(doc.id);
                      });
                      return next;
                    })
                  }
                />
              </TableHead>
              <TableHead
                aria-sort={
                  sort.field === "displayName"
                    ? sort.direction === 1
                      ? "ascending"
                      : "descending"
                    : "none"
                }
              >
                {sortHeader("displayName", "名称")}
              </TableHead>
              <TableHead>来源</TableHead>
              <TableHead>分块数</TableHead>
              <TableHead title="文档使用的切分模板">解析</TableHead>
              <TableHead>状态</TableHead>
              <TableHead
                aria-sort={
                  sort.field === "createdAt"
                    ? sort.direction === 1
                      ? "ascending"
                      : "descending"
                    : "none"
                }
              >
                {sortHeader("createdAt", "上传时间")}
              </TableHead>
              <TableHead
                aria-sort={
                  sort.field === "updatedAt"
                    ? sort.direction === 1
                      ? "ascending"
                      : "descending"
                    : "none"
                }
              >
                {sortHeader("updatedAt", "更新时间")}
              </TableHead>
              <TableHead>操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((document) => {
              const stage = statusOf(document),
                job = document.latestIngestion;
              const busy = pendingById.has(document.id);
              const active =
                !!job &&
                ![
                  "published",
                  "duplicate",
                  "retryable_failed",
                  "terminal_failed",
                  "canceled",
                  "action_required",
                ].includes(stage);
              const retry =
                !!job &&
                ["retryable_failed", "terminal_failed", "canceled"].includes(
                  stage,
                );
              const progress =
                !!job &&
                [
                  "mineru_submitted",
                  "mineru_processing",
                  "artifacts_saved",
                  "normalized",
                  "chunked",
                  "embedded",
                  "qdrant_staged",
                  "coverage_verified",
                ].includes(stage);
              return (
                <TableRow
                  key={document.id}
                  className="h-16"
                  data-document-id={document.id}
                  data-state={
                    selected.has(document.id) ? "selected" : undefined
                  }
                >
                  <TableCell>
                    <Checkbox
                      aria-label={`选择 ${document.displayName}`}
                      checked={selected.has(document.id)}
                      onCheckedChange={(checked) =>
                        select(document.id, checked)
                      }
                    />
                  </TableCell>
                  <TableCell>
                    <button
                      className="flex w-full min-w-0 items-center gap-3 text-left outline-none hover:text-[var(--ds-link)] focus-visible:underline disabled:cursor-default disabled:text-muted-foreground"
                      disabled={!document.currentVersionId}
                      title={document.displayName}
                      onClick={() => onOpen(document.id)}
                    >
                      <FileTypeIcon
                        mimeType={document.sourceMimeType}
                        filename={document.displayName}
                      />
                      <span className="document-filename">
                        {document.displayName}
                      </span>
                    </button>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {document.sourceKind === "local_file"
                      ? "本地文件"
                      : document.sourceKind === "web_page"
                        ? "公开网页"
                        : "文件链接"}
                  </TableCell>
                  <TableCell className="tabular-nums">
                    {document.chunkCount ?? "—"}
                  </TableCell>
                  <TableCell>
                    {document.effectiveTemplate ? (
                      <>
                        {onProcessing ? (
                          <button
                            type="button"
                            className="rounded-sm text-left hover:underline focus-visible:underline"
                            aria-label={`查看或更改 ${document.displayName} 的解析模板`}
                            title="查看或更改文档切分模板"
                            onClick={() =>
                              onProcessing([document.id], "chunking")
                            }
                          >
                            {chunkTemplateNames[document.effectiveTemplate]}
                          </button>
                        ) : (
                          <span>
                            {chunkTemplateNames[document.effectiveTemplate]}
                          </span>
                        )}
                        {document.publishedTemplate &&
                        document.publishedTemplate !==
                          document.effectiveTemplate ? (
                          <small
                            className="block text-muted-foreground"
                            title="重新处理后才会应用当前设置"
                          >
                            已发布：
                            {chunkTemplateNames[document.publishedTemplate]}
                          </small>
                        ) : null}
                      </>
                    ) : (
                      "—"
                    )}
                  </TableCell>
                  <TableCell>
                    <div
                      className="grid grid-cols-[minmax(0,1fr)_40px_24px] items-center gap-2"
                      data-status-slots="true"
                    >
                      <div className="relative h-10 min-w-0">
                        <div className="absolute inset-x-0 top-1/2 flex -translate-y-1/2 items-center justify-between gap-1">
                          <KnowledgeStatusBadge
                            status={stage}
                            coverage={document.indexCoverage}
                          />
                          {progress ? (
                            <span className="text-xs tabular-nums text-[var(--ds-text-information)]">
                              {job.progress}%
                            </span>
                          ) : null}
                        </div>
                        {progress ? (
                          <Progress
                            aria-label={`${document.displayName}处理进度`}
                            className="absolute inset-x-0 bottom-0 w-full"
                            max={100}
                            value={job.progress}
                          />
                        ) : null}
                      </div>
                      <span data-status-action="true">
                        {active ? (
                          <Button
                            variant="outline"
                            size="xs"
                            disabled={busy || stage === "cancel_requested"}
                            onClick={() =>
                              void onCancel(job.id).catch(() => undefined)
                            }
                          >
                            取消
                          </Button>
                        ) : retry ? (
                          <Button
                            variant="outline"
                            size="xs"
                            disabled={busy}
                            onClick={() =>
                              void onRetry(job.id).catch(() => undefined)
                            }
                          >
                            重试
                          </Button>
                        ) : null}
                      </span>
                      <Button
                        variant="ghost"
                        size="icon-xs"
                        aria-label={`${document.displayName}的信息`}
                        onClick={() => setInfo(document.id)}
                      >
                        <EyeIcon />
                      </Button>
                    </div>
                  </TableCell>
                  <TableCell className="text-xs tabular-nums text-muted-foreground">
                    {date(document.createdAt)}
                  </TableCell>
                  <TableCell className="text-xs tabular-nums text-muted-foreground">
                    {date(document.updatedAt)}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-3">
                      <Switch
                        size="sm"
                        checked={document.enabled}
                        disabled={
                          busy ||
                          !document.currentVersionId ||
                          document.state !== "active"
                        }
                        aria-label={`启用 ${document.displayName}`}
                        onCheckedChange={(checked) =>
                          void onPatch(document.id, {
                            expectedRevision: document.revision,
                            enabled: checked,
                          }).catch(() => undefined)
                        }
                      />
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={
                            <Button
                              variant="outline"
                              size="icon"
                              aria-label={`${document.displayName}的操作`}
                              disabled={busy}
                            />
                          }
                        >
                          <MoreHorizontalIcon />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuGroup>
                            <DropdownMenuItem
                              onClick={() => setRename(document)}
                            >
                              <PencilIcon />
                              重命名
                            </DropdownMenuItem>
                            {onProcessing ? (
                              <>
                                <DropdownMenuItem
                                  onClick={() =>
                                    onProcessing([document.id], "metadata")
                                  }
                                >
                                  编辑元数据
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() =>
                                    onProcessing([document.id], "chunking")
                                  }
                                >
                                  切分模板
                                </DropdownMenuItem>
                              </>
                            ) : null}
                            {onReplace ? (
                              <DropdownMenuItem
                                onClick={() =>
                                  void onReplace(document.id).catch(
                                    () => undefined,
                                  )
                                }
                              >
                                选择替换文件
                              </DropdownMenuItem>
                            ) : null}
                            {onReprocess && document.currentVersionId ? (
                              <DropdownMenuItem
                                onClick={() => onReprocess([document.id])}
                              >
                                重新处理
                              </DropdownMenuItem>
                            ) : null}
                            <DropdownMenuItem
                              onClick={() =>
                                void onDownload(document).catch(() => undefined)
                              }
                            >
                              <DownloadIcon />
                              下载
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              variant="destructive"
                              onClick={() => setRemove(document)}
                            >
                              <Trash2Icon />
                              删除
                            </DropdownMenuItem>
                          </DropdownMenuGroup>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
            {!rows.length ? (
              <TableRow>
                <TableCell
                  colSpan={9}
                  className="h-32 text-center text-muted-foreground"
                >
                  {documents.length ? "没有符合条件的文档" : "暂无文档"}
                </TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
      </div>
      <footer className="library-footer">
        {rows.length === documents.length
          ? `共 ${documents.length} 个文件`
          : `显示 ${rows.length} / ${documents.length} 个文件`}
      </footer>
      {selectedDocuments.length ? (
        <div
          role="toolbar"
          aria-label="文档批量操作"
          className="absolute bottom-6 left-1/2 flex -translate-x-1/2 items-center gap-2 rounded-[var(--ds-radius-large)] border bg-popover px-3 py-2 shadow-[var(--ds-shadow-overlay)]"
        >
          <Badge variant="count">已选择 {selectedDocuments.length}</Badge>
          {onProcessing ? (
            <Button
              variant="ghost"
              size="sm"
              disabled={selectionBusy}
              onClick={() =>
                onProcessing(
                  selectedDocuments.map(({ id }) => id),
                  "metadata",
                )
              }
            >
              批量编辑元数据
            </Button>
          ) : null}
          {onReprocess ? (
            <Button
              variant="ghost"
              size="sm"
              disabled={
                selectionBusy ||
                selectedDocuments.some(
                  ({ currentVersionId }) => !currentVersionId,
                )
              }
              onClick={() => onReprocess(selectedDocuments.map(({ id }) => id))}
            >
              重新处理
            </Button>
          ) : null}
          <Button
            variant="ghost"
            size="sm"
            disabled={selectionBusy}
            onClick={() => void batch("enable").catch(() => undefined)}
          >
            <CircleCheckIcon />
            启用
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={selectionBusy}
            onClick={() => void batch("disable").catch(() => undefined)}
          >
            <CircleXIcon />
            禁用
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={selectionBusy}
            onClick={() => void batch("download").catch(() => undefined)}
          >
            <DownloadIcon />
            下载
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={selectionBusy}
            onClick={() => setDeleteBatch(true)}
          >
            <Trash2Icon />
            删除
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setSelected(new Set())}
          >
            取消
          </Button>
        </div>
      ) : null}
      {rename ? (
        <RenameDocumentDialog
          key={rename.id}
          document={rename}
          onClose={() => setRename(null)}
          onSubmit={(name) =>
            onPatch(rename.id, {
              expectedRevision: rename.revision,
              displayName: name,
            })
          }
        />
      ) : null}
      <DeleteDialog
        label="删除文档"
        description={`确定删除“${remove?.displayName ?? ""}”及其解析产物和索引？此操作无法撤销。`}
        open={!!remove}
        onOpenChange={(open) => {
          if (!open) setRemove(null);
        }}
        onDelete={async () => {
          if (remove) {
            await onDelete(remove.id);
            setSelected((previous) => {
              const next = new Set(previous);
              next.delete(remove.id);
              return next;
            });
          }
        }}
      />
      <DeleteDialog
        label="删除所选文档"
        description={`确定删除这 ${selectedDocuments.length} 个文档及其解析产物和索引？此操作无法撤销。`}
        open={deleteBatch}
        onOpenChange={setDeleteBatch}
        onDelete={() => batch("delete")}
      />
      <DocumentInfoDialog
        documentId={info}
        onClose={() => setInfo(null)}
        load={onInfo}
      />
    </section>
  );
}

function RenameDocumentDialog({
  document,
  onClose,
  onSubmit,
}: {
  document: Doc;
  onClose: () => void;
  onSubmit: (name: string) => Promise<void>;
}) {
  const draftKey = `knowledge-document-name-draft:${document.id}`;
  const [name, setName] = useState(() => {
      try {
        return sessionStorage.getItem(draftKey) ?? document.displayName;
      } catch {
        return document.displayName;
      }
    }),
    [pending, setPending] = useState(false),
    [error, setError] = useState(false);
  const id = useId();
  function clearDraft() {
    try {
      sessionStorage.removeItem(draftKey);
    } catch {
      // Ordinary names remain editable when storage is unavailable.
    }
  }
  function cancel() {
    if (pending) return;
    clearDraft();
    onClose();
  }
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) cancel();
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>重命名文档</DialogTitle>
        </DialogHeader>
        <form
          className="flex flex-col gap-4"
          onSubmit={async (event) => {
            event.preventDefault();
            if (!name.trim() || pending) return;
            setPending(true);
            setError(false);
            try {
              await onSubmit(name.trim());
              clearDraft();
              onClose();
            } catch {
              setError(true);
            } finally {
              setPending(false);
            }
          }}
        >
          <Field data-invalid={error}>
            <FieldLabel htmlFor={id}>文档名称</FieldLabel>
            <Input
              id={id}
              value={name}
              maxLength={255}
              autoComplete="off"
              disabled={pending}
              onChange={(event) => {
                const value = event.target.value;
                setName(value);
                try {
                  sessionStorage.setItem(draftKey, value);
                } catch {
                  // Failure feedback retains the in-memory draft.
                }
              }}
              aria-invalid={error}
            />
            {error ? <FieldError>保存失败，请重试</FieldError> : null}
          </Field>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={cancel}
            >
              取消
            </Button>
            <Button type="submit" disabled={pending || !name.trim()}>
              {pending ? "保存中…" : "保存"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
