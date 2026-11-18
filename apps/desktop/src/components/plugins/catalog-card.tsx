"use client";
import { useId, useState } from "react";
import {
  MoreHorizontal,
  Plus,
  Settings,
  Trash2,
  Loader2,
  X,
  RotateCcw,
} from "lucide-react";
import { Item } from "@/components/ui/item";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import { PluginIcon } from "./plugins/plugin-icon";
import {
  catalogEntryTitle,
  catalogEntryDescription,
  catalogEntryInstalled,
  catalogEntryStatus,
  type CatalogEntry,
} from "@/lib/plugins/catalog-model";
import type { PluginOperationV3 } from "@/lib/plugins/view-types";

function CatalogCardFrame(props: React.ComponentProps<"div">) {
  return (
    <Item
      {...props}
      variant="outline"
      className="group/catalog-card relative grid h-[104px] min-w-0 grid-cols-[36px_minmax(0,1fr)_36px] grid-rows-[minmax(0,1fr)] items-start gap-3 p-[18px] text-left"
    />
  );
}

export function CatalogCardSkeleton() {
  return (
    <CatalogCardFrame aria-hidden="true">
      <Skeleton className="size-9 rounded-[var(--ds-radius-medium)]" />
      <div className="min-w-0">
        <Skeleton className="h-5 w-28 max-w-full" />
        <Skeleton className="mt-1 h-10 w-full" />
      </div>
      <Skeleton className="size-6 place-self-center" />
    </CatalogCardFrame>
  );
}

export function CatalogCard({
  entry,
  operation,
  busy,
  onOpen,
  onInstall,
  onCancel,
  onUninstall,
}: {
  entry: CatalogEntry;
  operation: PluginOperationV3 | null;
  busy: boolean;
  onOpen: () => void;
  onInstall: () => void;
  onCancel: () => void;
  onUninstall: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const titleId = useId();
  const title = catalogEntryTitle(entry),
    description = catalogEntryDescription(entry),
    installed = catalogEntryInstalled(entry),
    status = catalogEntryStatus(entry);
  const pending =
    operation?.state === "queued" || operation?.state === "running";
  const action =
    operation?.kind === "update"
      ? "更新"
      : operation?.kind === "uninstall"
        ? "卸载"
        : "安装";
  const percentage =
    operation?.bytesTotal && operation.bytesCompleted != null
      ? Math.min(
          100,
          Math.round((operation.bytesCompleted / operation.bytesTotal) * 100),
        )
      : null;
  const retry = !installed && operation?.state === "failed";
  return (
    <CatalogCardFrame data-menu-open={menuOpen || undefined}>
      <Button
        variant="ghost"
        aria-label={title}
        className="absolute inset-0 h-full w-full p-0"
        onClick={onOpen}
      />
      <div className="pointer-events-none relative size-9 shrink-0">
        <PluginIcon plugin={entry.plugin} className="size-full" />
      </div>
      <div className="pointer-events-none relative min-w-0">
        <div className="flex min-w-0 items-center gap-2">
          <span id={titleId} className="truncate text-body font-medium">
            {title}
          </span>
          <span className="flex w-16 shrink-0 items-center gap-1 whitespace-nowrap text-body-small text-muted-foreground">
            {status ? (
              <>
                <span
                  aria-hidden="true"
                  className={`size-1.5 shrink-0 rounded-full ${status.tone === "success" ? "bg-[var(--ds-icon-success)]" : status.tone === "warning" ? "bg-[var(--ds-icon-warning)]" : "bg-[var(--ds-icon-subtle)]"}`}
                />
                {status.label}
              </>
            ) : null}
          </span>
        </div>
        <p className="mt-1 line-clamp-2 h-10 text-body text-muted-foreground">
          {description}
        </p>
      </div>
      <div className="relative z-10 place-self-center">
        {pending ? (
          <CatalogOperationAction operation={operation!} onCancel={onCancel} />
        ) : installed ? (
          <DropdownMenu open={menuOpen} onOpenChange={setMenuOpen}>
            <DropdownMenuTrigger
              render={
                <Button
                  size="icon"
                  variant="outline"
                  disabled={busy}
                  aria-label="更多操作"
                  aria-describedby={titleId}
                />
              }
            >
              <MoreHorizontal aria-hidden="true" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={onOpen}>
                <Settings />
                管理
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem variant="destructive" onClick={onUninstall}>
                <Trash2 />
                卸载
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : (
          <Button
            size="icon"
            variant="ghost"
            disabled={busy}
            aria-label={retry ? "重试安装" : "安装"}
            aria-describedby={titleId}
            onClick={onInstall}
          >
            {retry ? <RotateCcw /> : <Plus />}
          </Button>
        )}
      </div>
      {pending ? (
        <div className="pointer-events-none absolute inset-x-[18px] bottom-2">
          <Progress
            aria-label={`${action}进度`}
            value={percentage}
            className="gap-0 [&_[data-slot=progress-track]]:h-0.5"
          />
          {percentage !== null ? (
            <span className="absolute -top-4 right-0 text-body-small text-muted-foreground">
              {percentage}%
            </span>
          ) : null}
        </div>
      ) : null}
      {operation?.state === "failed" ? (
        <span className="pointer-events-none absolute bottom-1 right-[18px] text-body-small text-destructive">
          未完成
        </span>
      ) : null}
    </CatalogCardFrame>
  );
}

export function CatalogOperationAction({
  operation,
  onCancel,
}: {
  operation: PluginOperationV3;
  onCancel: () => void;
}) {
  const action =
    operation.kind === "update"
      ? "更新"
      : operation.kind === "uninstall"
        ? "卸载"
        : "安装";
  return (
    <Button
      size="icon"
      variant="ghost"
      className="group/action"
      disabled={!!operation?.cancelRequested || !operation?.canCancel}
      aria-busy="true"
      aria-label={
        operation?.cancelRequested
          ? "正在取消"
          : operation?.canCancel
            ? `取消${action}`
            : `正在${action}`
      }
      onClick={onCancel}
    >
      <Loader2
        className={
          operation?.canCancel && !operation.cancelRequested
            ? "animate-spin group-hover/action:hidden group-focus-visible/action:hidden [@media(hover:none)]:hidden"
            : "animate-spin"
        }
      />
      {operation?.canCancel && !operation.cancelRequested ? (
        <X className="hidden group-hover/action:block group-focus-visible/action:block [@media(hover:none)]:block" />
      ) : null}
    </Button>
  );
}
