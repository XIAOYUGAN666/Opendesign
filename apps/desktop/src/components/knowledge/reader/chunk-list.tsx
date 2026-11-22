"use client";
import { useEffect, useState } from "react";
import {
  PencilIcon,
  Trash2Icon,
  LocateFixedIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CircleCheckIcon,
  CircleXIcon,
} from "lucide-react";
import { Checkbox } from "@/components/ui/checkbox";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select";
import { ChunkContent, KIND_LABELS, readChunkContent } from "./chunk-content";
import { formatKnowledgeLocation } from "@/components/knowledge/shared/source-location";
import type { KnowledgeClient } from "@/lib/api-server/knowledge-client";
import type {
  KnowledgeChunkPage,
  KnowledgeChunkView,
  KnowledgeChunkContent,
} from "@/lib/api-server/knowledge-contract";

type Row = KnowledgeChunkView;
type Context = { client: KnowledgeClient; baseId: string; documentId: string };
type Actions = {
  readOnly?: boolean;
  locateStructured?: boolean;
  onLocate: (row: Row) => void;
  onEdit: (row: Row, content: KnowledgeChunkContent) => void;
  onDelete: (row: Row) => void;
  onToggle: (row: Row) => Promise<void>;
};
export function ChunkList({
  page,
  compact,
  setCompact,
  onPage,
  onPageSize,
  pendingById,
  onBatch,
  selectionScope,
  ...props
}: Context &
  Actions & {
    page: KnowledgeChunkPage;
    selectionScope: string;
    compact: boolean;
    setCompact: (value: boolean) => void;
    onPage: (value: number) => void;
    onPageSize: (value: 10 | 20 | 50 | 100) => void;
    pendingById: ReadonlyMap<string, unknown>;
    onBatch: (
      action: "enable" | "disable" | "delete",
      rows: Row[],
    ) => Promise<void>;
  }) {
  const [selected, setSelected] = useState(new Map<string, Row>());
  useEffect(() => {
    // A new search/filter starts a new selection, never submitting hidden targets.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelected(new Map());
  }, [selectionScope]);
  const count = page.filteredTotal,
    totalPages = Math.max(1, Math.ceil(count / page.pageSize));
  const all =
    !!page.items.length && page.items.every((row) => selected.has(row.chunkId));
  const busy = [...selected.keys()].some((id) => pendingById.has(id));
  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div className="flex h-12 shrink-0 items-center justify-between border-b px-5">
        <label className="flex items-center gap-2 text-xs text-muted-foreground">
          <Checkbox
            disabled={props.readOnly}
            checked={all}
            indeterminate={
              !all && page.items.some((row) => selected.has(row.chunkId))
            }
            onCheckedChange={(checked) =>
              setSelected((previous) => {
                const next = new Map(previous);
                page.items.forEach((row) => {
                  if (checked) next.set(row.chunkId, row);
                  else next.delete(row.chunkId);
                });
                return next;
              })
            }
          />
          选择所有
        </label>
        <ToggleGroup
          value={[compact ? "compact" : "full"]}
          onValueChange={(value) => {
            if (value.length) setCompact(value[0] === "compact");
          }}
          variant="outline"
          size="sm"
        >
          <ToggleGroupItem value="full">全文</ToggleGroupItem>
          <ToggleGroupItem value="compact">省略</ToggleGroupItem>
        </ToggleGroup>
      </div>
      <div
        className="flex min-h-0 flex-1 flex-col gap-4 overflow-auto p-5 pb-24"
        aria-label="分块列表"
      >
        {page.items.map((row) => (
          <ChunkRow
            key={row.chunkId}
            row={row}
            compact={compact}
            selected={selected.has(row.chunkId)}
            busy={pendingById.has(row.chunkId)}
            onSelect={(checked) =>
              setSelected((previous) => {
                const next = new Map(previous);
                if (checked) next.set(row.chunkId, row);
                else next.delete(row.chunkId);
                return next;
              })
            }
            {...props}
          />
        ))}
        {!page.items.length ? (
          <p className="py-12 text-center text-sm text-muted-foreground">
            暂无符合条件的分块
          </p>
        ) : null}
      </div>
      <footer className="flex h-14 shrink-0 items-center justify-between gap-2 border-t px-5 text-xs text-muted-foreground">
        <span>共 {count} 条</span>
        <div className="flex items-center gap-2">
          <Button
            size="icon-xs"
            variant="ghost"
            disabled={page.page <= 1}
            aria-label="上一页"
            onClick={() => onPage(page.page - 1)}
          >
            <ChevronLeftIcon />
          </Button>
          <span>
            {page.page} / {totalPages}
          </span>
          <Button
            size="icon-xs"
            variant="ghost"
            disabled={page.page >= totalPages}
            aria-label="下一页"
            onClick={() => onPage(page.page + 1)}
          >
            <ChevronRightIcon />
          </Button>
        </div>
        <Select
          value={String(page.pageSize)}
          onValueChange={(value) => {
            if (value) onPageSize(Number(value) as 10 | 20 | 50 | 100);
          }}
        >
          <SelectTrigger size="sm" aria-label="每页分块数量">
            <SelectValue>{page.pageSize} 条 / 页</SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectGroup>
              {[10, 20, 50, 100].map((size) => (
                <SelectItem value={String(size)} key={size}>
                  {size} 条 / 页
                </SelectItem>
              ))}
            </SelectGroup>
          </SelectContent>
        </Select>
      </footer>
      {selected.size ? (
        <div
          role="toolbar"
          aria-label="分块批量操作"
          className="absolute bottom-16 left-1/2 flex -translate-x-1/2 items-center gap-1 rounded-[var(--ds-radius-large)] border bg-popover p-2 shadow-[var(--ds-shadow-overlay)]"
        >
          <Badge variant="count">已选择 {selected.size}</Badge>
          {(["enable", "disable", "delete"] as const).map((action) => {
            const Icon =
              action === "enable"
                ? CircleCheckIcon
                : action === "disable"
                  ? CircleXIcon
                  : Trash2Icon;
            return (
              <Button
                key={action}
                size="sm"
                variant="ghost"
                disabled={busy}
                onClick={() =>
                  void onBatch(
                    action,
                    [...selected.values()].map(
                      (row) =>
                        page.items.find(
                          (current) => current.chunkId === row.chunkId,
                        ) ?? row,
                    ),
                  )
                    .then(() => setSelected(new Map()))
                    .catch(() => undefined)
                }
              >
                <Icon />
                {action === "enable"
                  ? "启用"
                  : action === "disable"
                    ? "禁用"
                    : "删除"}
              </Button>
            );
          })}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setSelected(new Map())}
          >
            取消
          </Button>
        </div>
      ) : null}
    </div>
  );
}
function ChunkRow({
  row,
  compact,
  selected,
  busy,
  onSelect,
  ...props
}: Context &
  Actions & {
    row: Row;
    compact: boolean;
    selected: boolean;
    busy: boolean;
    onSelect: (value: boolean) => void;
  }) {
  const [content, setContent] = useState<KnowledgeChunkContent | null>(
      row.content ?? null,
    ),
    [error, setError] = useState(false),
    [retry, setRetry] = useState(0);
  const { client, baseId, documentId } = props;
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    void readChunkContent(
      { client, baseId, documentId, versionId: row.versionId },
      row,
      controller.signal,
    )
      .then((value) => {
        if (active) {
          setContent(value);
          setError(false);
        }
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [client, baseId, documentId, row, retry]);
  return (
    <article
      data-chunk-id={row.chunkId}
      className="flex min-w-0 flex-col gap-3 rounded-[var(--ds-radius-large)] border p-4 transition-colors hover:bg-[var(--ds-background-neutral-subtle-hovered)] data-[selected=true]:border-[var(--ds-border-selected)] data-[selected=true]:bg-[var(--ds-background-selected)]"
      data-selected={selected}
    >
      <header className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Checkbox
            disabled={props.readOnly}
            aria-label={`选择分块 ${row.chunkId}`}
            checked={selected}
            onCheckedChange={onSelect}
          />
          <Badge variant="tag">{KIND_LABELS[row.pointKind]}</Badge>
          <span className="text-xs text-muted-foreground">
            {formatKnowledgeLocation(row.location)}
          </span>
        </div>
        <Switch
          size="sm"
          checked={row.enabled}
          disabled={busy || props.readOnly}
          aria-label={`启用分块 ${row.chunkId}`}
          onCheckedChange={() =>
            void props.onToggle(row).catch(() => undefined)
          }
        />
      </header>
      {error ? (
        <Button
          variant="outline"
          onClick={() => setRetry((value) => value + 1)}
        >
          内容读取失败，重试
        </Button>
      ) : content ? (
        <ChunkContent
          content={content}
          compact={compact}
          client={props.client}
          baseId={props.baseId}
          documentId={props.documentId}
          versionId={row.versionId}
        />
      ) : (
        <Skeleton className="h-24" />
      )}
      <footer className="flex items-center justify-between border-t pt-2">
        <Button
          variant="ghost"
          size="xs"
          disabled={
            !(props.locateStructured && row.location.kind !== "unknown") &&
            !row.sourceLinks?.some((link) => link.pageIndex != null)
          }
          onClick={() => props.onLocate(row)}
        >
          <LocateFixedIcon />
          定位原文
        </Button>
        <div className="flex gap-1">
          <Button
            size="xs"
            variant="ghost"
            disabled={
              props.readOnly ||
              busy ||
              !content ||
              !(row.editableFields ?? []).length
            }
            onClick={() => {
              if (content) props.onEdit(row, content);
            }}
          >
            <PencilIcon />
            编辑
          </Button>
          <Button
            size="xs"
            variant="ghost"
            disabled={busy || props.readOnly}
            onClick={() => props.onDelete(row)}
          >
            <Trash2Icon />
            删除
          </Button>
        </div>
      </footer>
    </article>
  );
}
