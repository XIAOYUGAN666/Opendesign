"use client";

import {
  useCallback,
  useId,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { createPortal } from "react-dom";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  closestCenter,
  defaultDropAnimationSideEffects,
  useSensor,
  useSensors,
  type CollisionDetection,
  type DragEndEvent,
  type Modifier,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  rectSortingStrategy,
  sortableKeyboardCoordinates,
  useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  FolderClosedIcon,
  GripVerticalIcon,
  MoreHorizontalIcon,
  PencilIcon,
  Trash2Icon,
} from "lucide-react";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  CardFooter,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import type { KnowledgeBaseSummary } from "@/lib/api-server/knowledge-contract";
import { cn } from "@/lib/utils";

const updatedDate = new Intl.DateTimeFormat("zh-CN", {
  month: "long",
  day: "numeric",
});
const motionQuery = "(prefers-reduced-motion: reduce)";
const getReducedMotion = () =>
  window.matchMedia?.(motionQuery).matches ?? false;
function subscribeMotion(callback: () => void) {
  const query = window.matchMedia?.(motionQuery);
  query?.addEventListener("change", callback);
  return () => query?.removeEventListener("change", callback);
}
const lift: Modifier = ({ transform }) => ({
  ...transform,
  scaleX: 1.02,
  scaleY: 1.02,
});
type Actions = {
  onOpen: (id: string) => void;
  onRename: (id: string) => void;
  onDelete: (id: string) => void;
};
export function KnowledgeList({
  bases,
  manualEnabled = false,
  onOpen,
  onRename,
  onDelete,
  onReorder,
}: Actions & {
  bases: readonly KnowledgeBaseSummary[];
  manualEnabled?: boolean;
  onReorder: (ids: string[]) => Promise<void>;
}) {
  const id = useId();
  const reducedMotion = useSyncExternalStore(
    subscribeMotion,
    getReducedMotion,
    () => false,
  );
  const [activeId, setActiveId] = useState<string | null>(null);
  const [draft, setDraft] = useState<string[] | null>(null);
  const [saving, setSaving] = useState(false);
  const settling = useRef(false);
  const grid = useRef<HTMLDivElement | null>(null);
  const original = useMemo(() => bases.map((base) => base.id), [bases]);
  const byId = useMemo(
    () => new Map(bases.map((base) => [base.id, base])),
    [bases],
  );
  const ids = draft
    ? [
        ...draft.filter((key) => byId.has(key)),
        ...original.filter((key) => !draft.includes(key)),
      ]
    : original;
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, {
      activationConstraint: { delay: 250, tolerance: 5 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  );
  const collisionDetection = useCallback<CollisionDetection>((args) => {
    const bounds = grid.current?.getBoundingClientRect();
    const point = args.pointerCoordinates;
    if (
      point &&
      bounds &&
      (point.x < bounds.left ||
        point.x > bounds.right ||
        point.y < bounds.top ||
        point.y > bounds.bottom)
    )
      return [];
    return closestCenter(args);
  }, []);
  async function finish({ active, over }: DragEndEvent) {
    setActiveId(null);
    if (!over || active.id === over.id || settling.current || !manualEnabled)
      return;
    const from = original.indexOf(String(active.id));
    const to = original.indexOf(String(over.id));
    if (from < 0 || to < 0) return;
    const next = arrayMove(original, from, to);
    settling.current = true;
    setSaving(true);
    setDraft(next);
    try {
      await onReorder(next);
    } catch {
      // The existing command owner reports the failure; restore its authoritative order.
    } finally {
      settling.current = false;
      setSaving(false);
      setDraft(null);
    }
  }
  const activeBase = activeId ? byId.get(activeId) : null;
  return (
    <DndContext
      id={id}
      sensors={sensors}
      collisionDetection={collisionDetection}
      accessibility={{
        screenReaderInstructions: {
          draggable:
            "按空格或回车抓起知识库，方向键调整位置，空格或回车放下，Escape 取消。",
        },
        announcements: {
          onDragStart: ({ active }) =>
            `已抓起${byId.get(String(active.id))?.name ?? "知识库"}`,
          onDragOver: ({ over }) =>
            over
              ? `目标位置 ${ids.indexOf(String(over.id)) + 1}`
              : "移出可放置区域",
          onDragEnd: ({ over }) => (over ? "已放下知识库" : "已取消排序"),
          onDragCancel: () => "已取消排序",
        },
      }}
      onDragStart={({ active }) => setActiveId(String(active.id))}
      onDragCancel={() => setActiveId(null)}
      onDragEnd={(event) => void finish(event)}
    >
      <SortableContext items={ids} strategy={rectSortingStrategy}>
        <div
          ref={grid}
          aria-label="全部知识库"
          className={cn(
            "grid grid-cols-1 gap-5 min-[800px]:grid-cols-2 min-[1200px]:grid-cols-3",
            activeId && "cursor-grabbing [&_*]:cursor-grabbing",
          )}
        >
          {ids.map((key) => {
            const base = byId.get(key);
            return base ? (
              <SortableKnowledgeCard
                key={key}
                base={base}
                manualEnabled={manualEnabled}
                saving={saving}
                reducedMotion={reducedMotion}
                onOpen={onOpen}
                onRename={onRename}
                onDelete={onDelete}
              />
            ) : null;
          })}
        </div>
      </SortableContext>
      {typeof document !== "undefined"
        ? createPortal(
            <DragOverlay
              adjustScale
              modifiers={reducedMotion ? undefined : [lift]}
              style={{ zIndex: "var(--layer-menu)", pointerEvents: "none" }}
              dropAnimation={
                reducedMotion
                  ? null
                  : {
                      duration: 180,
                      easing: "cubic-bezier(.2,.8,.3,1)",
                      sideEffects: defaultDropAnimationSideEffects({
                        styles: { active: { opacity: "0" } },
                      }),
                    }
              }
            >
              {activeBase ? (
                <Card
                  aria-hidden="true"
                  data-knowledge-drag-overlay=""
                  surface="overlay"
                  size="sm"
                  className="h-[146px] gap-0 py-0"
                >
                  <KnowledgeCardContent base={activeBase} />
                </Card>
              ) : null}
            </DragOverlay>,
            document.body,
          )
        : null}
    </DndContext>
  );
}
function SortableKnowledgeCard({
  base,
  manualEnabled,
  saving,
  reducedMotion,
  onOpen,
  onRename,
  onDelete,
}: Actions & {
  base: KnowledgeBaseSummary;
  manualEnabled: boolean;
  saving: boolean;
  reducedMotion: boolean;
}) {
  const {
    attributes,
    listeners,
    setNodeRef,
    setActivatorNodeRef,
    transform,
    transition,
    isDragging,
    active,
  } = useSortable({
    id: base.id,
    disabled: !manualEnabled || saving,
    transition: reducedMotion
      ? null
      : { duration: 200, easing: "cubic-bezier(.2,.8,.3,1)" },
  });
  return (
    <div
      ref={setNodeRef}
      data-base-id={base.id}
      style={{ transform: CSS.Transform.toString(transform), transition }}
    >
      <Card
        surface="raised"
        size="sm"
        role="link"
        tabIndex={0}
        aria-label={base.name}
        data-drag-placeholder={isDragging || undefined}
        className={cn(
          "group relative h-[146px] cursor-pointer select-none gap-0 overflow-visible py-0 transition-shadow hover:shadow-[var(--ds-shadow-overlay)] hover:ring-[var(--ds-border-selected)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          isDragging &&
            "bg-[var(--ds-background-selected)] opacity-40 ring-2 ring-[var(--ds-border-selected)]",
        )}
        onClick={() => {
          if (!active) onOpen(base.id);
        }}
        onKeyDown={(event) => {
          if (
            event.target === event.currentTarget &&
            event.key === "Enter" &&
            !active
          )
            onOpen(base.id);
        }}
      >
        <KnowledgeCardContent base={base} />
        {manualEnabled ? (
          <Button
            ref={setActivatorNodeRef}
            {...attributes}
            {...listeners}
            variant="outline"
            size="icon-sm"
            aria-label={`拖动${base.name}`}
            className="absolute top-[26px] -left-3 cursor-grab touch-none opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100 active:cursor-grabbing [@media(pointer:coarse)]:opacity-100"
            onClick={(event) => event.stopPropagation()}
          >
            <GripVerticalIcon />
          </Button>
        ) : null}
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                size="icon-sm"
                variant="ghost"
                aria-label={`${base.name}的操作`}
                className="absolute top-[26px] right-3"
                onClick={(event) => event.stopPropagation()}
              />
            }
          >
            <MoreHorizontalIcon />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuGroup>
              <DropdownMenuItem
                onClick={(event) => {
                  event.stopPropagation();
                  onRename(base.id);
                }}
              >
                <PencilIcon />
                重命名
              </DropdownMenuItem>
              <DropdownMenuItem
                variant="destructive"
                onClick={(event) => {
                  event.stopPropagation();
                  onDelete(base.id);
                }}
              >
                <Trash2Icon />
                删除
              </DropdownMenuItem>
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </Card>
    </div>
  );
}
function KnowledgeCardContent({ base }: { base: KnowledgeBaseSummary }) {
  return (
    <>
      <CardHeader className="flex min-w-0 flex-row items-center gap-3 px-5 pt-[22px] pr-12">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-[var(--ds-radius-medium)] bg-[var(--ds-background-brand-subtlest)] text-[var(--ds-icon-brand)]">
          <FolderClosedIcon className="size-5" aria-hidden="true" />
        </span>
        <CardTitle className="min-w-0 flex-1 truncate" title={base.name}>
          {base.name}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1" />
      <CardFooter className="justify-between gap-3 px-5 py-4 text-xs text-muted-foreground">
        <span>{base.documentCount} 个文档</span>
        <span>{updatedDate.format(new Date(base.updatedAt))}更新</span>
      </CardFooter>
    </>
  );
}
