"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  FolderClosedIcon,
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

type Drag = {
  id: string;
  original: string[];
  rect: DOMRect;
  startX: number;
  startY: number;
  x: number;
  y: number;
  keyboard: boolean;
};
export function KnowledgeList({
  bases,
  manualEnabled = false,
  onOpen,
  onRename,
  onDelete,
  onReorder,
}: {
  bases: readonly KnowledgeBaseSummary[];
  manualEnabled?: boolean;
  onOpen: (id: string) => void;
  onRename: (id: string) => void;
  onDelete: (id: string) => void;
  onReorder: (ids: string[]) => Promise<void>;
}) {
  const [draft, setDraft] = useState<string[] | null>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const dragRef = useRef<Drag | null>(null);
  const nodes = useRef(new Map<string, HTMLDivElement>());
  const rectangles = useRef(new Map<string, DOMRect>());
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pressed = useRef<{ x: number; y: number } | null>(null);
  const suppressedClick = useRef(false);
  const order = useRef<string[]>([]);
  const original = bases.map((base) => base.id);
  const ids = draft ?? original;
  useLayoutEffect(() => {
    order.current = ids;
  }, [ids]);
  const byId = new Map(bases.map((base) => [base.id, base]));
  const changed = ids.join(",");
  const capture = () => {
    rectangles.current = new Map(
      [...nodes.current].map(([id, node]) => [
        id,
        node.getBoundingClientRect(),
      ]),
    );
  };
  useLayoutEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    for (const [id, node] of nodes.current) {
      const old = rectangles.current.get(id),
        next = node.getBoundingClientRect();
      if (
        old &&
        id !== dragRef.current?.id &&
        (old.x !== next.x || old.y !== next.y)
      )
        node.animate?.(
          [
            { transform: `translate(${old.x - next.x}px,${old.y - next.y}px)` },
            { transform: "translate(0,0)" },
          ],
          { duration: 220, easing: "cubic-bezier(.2,.8,.2,1)" },
        );
    }
    rectangles.current.clear();
  }, [changed]);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );
  const move = (id: string, index: number) => {
    const next = order.current.filter((value) => value !== id);
    next.splice(Math.max(0, Math.min(index, next.length)), 0, id);
    capture();
    order.current = next;
    setDraft(next);
  };
  const finish = async (cancel = false) => {
    if (timer.current) clearTimeout(timer.current);
    pressed.current = null;
    const current = dragRef.current;
    if (!current) return;
    suppressedClick.current = true;
    dragRef.current = null;
    setDrag(null);
    if (cancel) {
      capture();
      setDraft(null);
      return;
    }
    try {
      if (order.current.join(",") !== current.original.join(","))
        await onReorder(order.current);
    } finally {
      capture();
      setDraft(null);
    }
  };
  const start = (id: string, x: number, y: number, keyboard = false) => {
    const node = nodes.current.get(id);
    if (!node) return;
    const current: Drag = {
      id,
      original: original.slice(),
      rect: node.getBoundingClientRect(),
      startX: x,
      startY: y,
      x: 0,
      y: 0,
      keyboard,
    };
    order.current = original.slice();
    setDraft(original.slice());
    dragRef.current = current;
    setDrag(current);
    suppressedClick.current = true;
  };
  const content = (base: KnowledgeBaseSummary) => (
    <>
      <CardHeader className="flex min-w-0 flex-row items-center gap-3 pr-12">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-accent text-primary">
          <FolderClosedIcon className="size-5" />
        </span>
        <CardTitle
          className="min-w-0 flex-1 truncate text-sm"
          title={base.name}
        >
          {base.name}
        </CardTitle>
      </CardHeader>
      <CardContent className="min-h-4" />
      <CardFooter className="justify-between gap-3 border-0 bg-transparent pb-4 text-xs text-muted-foreground">
        <span>{base.documentCount} 个文档</span>
        <span>
          {new Intl.DateTimeFormat("zh-CN", {
            month: "long",
            day: "numeric",
          }).format(new Date(base.updatedAt))}
          更新
        </span>
      </CardFooter>
    </>
  );
  return (
    <>
      <div
        aria-label="全部知识库"
        className="grid grid-cols-1 gap-4 min-[980px]:grid-cols-2 min-[1300px]:grid-cols-3"
      >
        {ids.map((id) => {
          const base = byId.get(id);
          if (!base) return null;
          return (
            <div
              key={id}
              ref={(node) => {
                if (node) nodes.current.set(id, node);
                else nodes.current.delete(id);
              }}
              data-base-id={id}
            >
              <Card
                role="link"
                tabIndex={0}
                aria-label={base.name}
                data-drag-placeholder={drag?.id === id || undefined}
                className={cn(
                  "group relative min-h-36 cursor-pointer transition-shadow hover:ring-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  drag?.id === id && "opacity-25 ring-2 ring-primary/50",
                )}
                onClick={() => {
                  if (suppressedClick.current) {
                    suppressedClick.current = false;
                    return;
                  }
                  onOpen(id);
                }}
                onKeyDown={(event) => {
                  if (event.target !== event.currentTarget) return;
                  if (event.key === "Enter" && !dragRef.current) {
                    onOpen(id);
                    return;
                  }
                  if (!manualEnabled) return;
                  if (event.key === " " && !dragRef.current) {
                    event.preventDefault();
                    start(id, 0, 0, true);
                  } else if (dragRef.current?.id === id) {
                    if (event.key === "Escape") {
                      event.preventDefault();
                      void finish(true);
                    } else if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      void finish().catch(() => undefined);
                    } else if (event.key.startsWith("Arrow")) {
                      event.preventDefault();
                      const node = nodes.current.get(id);
                      const width = node?.parentElement?.clientWidth ?? 1;
                      const columns = Math.max(
                        1,
                        Math.round(
                          width /
                            (node?.getBoundingClientRect().width || width),
                        ),
                      );
                      const delta =
                        event.key === "ArrowLeft"
                          ? -1
                          : event.key === "ArrowRight"
                            ? 1
                            : event.key === "ArrowUp"
                              ? -columns
                              : columns;
                      move(id, order.current.indexOf(id) + delta);
                    }
                  }
                }}
                onPointerDown={(event) => {
                  if (
                    !manualEnabled ||
                    event.button !== 0 ||
                    (event.target as HTMLElement).closest(
                      "button,[role=menuitem]",
                    )
                  )
                    return;
                  suppressedClick.current = false;
                  pressed.current = { x: event.clientX, y: event.clientY };
                  const node = event.currentTarget,
                    pointer = event.pointerId,
                    x = event.clientX,
                    y = event.clientY;
                  timer.current = setTimeout(() => {
                    start(id, x, y);
                    node.setPointerCapture?.(pointer);
                  }, 420);
                }}
                onPointerMove={(event) => {
                  const current = dragRef.current;
                  if (!current) {
                    if (
                      pressed.current &&
                      Math.hypot(
                        event.clientX - pressed.current.x,
                        event.clientY - pressed.current.y,
                      ) > 8
                    ) {
                      if (timer.current) clearTimeout(timer.current);
                      suppressedClick.current = true;
                    }
                    return;
                  }
                  if (current.id !== id || current.keyboard) return;
                  const next = {
                    ...current,
                    x: event.clientX - current.startX,
                    y: event.clientY - current.startY,
                  };
                  dragRef.current = next;
                  setDrag(next);
                  const target = document
                    .elementFromPoint?.(event.clientX, event.clientY)
                    ?.closest<HTMLElement>("[data-base-id]")?.dataset.baseId;
                  if (target && target !== id && order.current.includes(target))
                    move(id, order.current.indexOf(target));
                }}
                onPointerUp={() => {
                  if (timer.current) clearTimeout(timer.current);
                  pressed.current = null;
                  if (dragRef.current) void finish().catch(() => undefined);
                }}
                onPointerCancel={() => {
                  if (timer.current) clearTimeout(timer.current);
                  void finish(true);
                }}
                style={{ touchAction: manualEnabled ? "pan-y" : "auto" }}
              >
                {content(base)}
                <DropdownMenu>
                  <DropdownMenuTrigger
                    render={
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        aria-label={`${base.name}的操作`}
                        className="absolute top-4 right-3 opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 data-popup-open:opacity-100"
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
                          onRename(id);
                        }}
                      >
                        <PencilIcon />
                        重命名
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        variant="destructive"
                        onClick={(event) => {
                          event.stopPropagation();
                          onDelete(id);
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
        })}
      </div>
      {drag && !drag.keyboard && typeof document !== "undefined"
        ? createPortal(
            <Card
              aria-hidden="true"
              className="pointer-events-none fixed z-40 scale-[1.04] rotate-1 shadow-2xl ring-2 ring-primary/40"
              style={{
                left: drag.rect.left + drag.x,
                top: drag.rect.top + drag.y,
                width: drag.rect.width,
                height: drag.rect.height,
              }}
            >
              {byId.get(drag.id) ? content(byId.get(drag.id)!) : null}
            </Card>,
            document.body,
          )
        : null}
      <span role="status" className="sr-only">
        {drag ? "已抓起知识库，可移动排序，按 Escape 取消" : ""}
      </span>
    </>
  );
}
