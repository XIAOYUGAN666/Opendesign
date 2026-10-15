"use client";

import { X } from "lucide-react";
import { useState, type ComponentProps } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { PluginDetail } from "./plugin-detail";

export function PluginDetailDialog({
  onClose,
  ...detail
}: ComponentProps<typeof PluginDetail> & {
  readonly onClose: () => void;
}) {
  const [actionsTarget, setActionsTarget] = useState<HTMLDivElement | null>(
    null,
  );
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent
        showCloseButton={false}
        className="flex h-[min(90vh,62rem)] w-[min(92vw,100rem)] max-w-none flex-col gap-0 overflow-hidden p-0 sm:max-w-none"
      >
        <header className="flex shrink-0 items-center justify-between gap-4 border-b px-6 py-4">
          <div className="min-w-0">
            <DialogTitle className="truncate text-lg">
              {detail.plugin.displayName}
            </DialogTitle>
            <DialogDescription className="line-clamp-1">
              {detail.plugin.description ??
                detail.plugin.presentation.description}
            </DialogDescription>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <div
              ref={setActionsTarget}
              className="flex flex-wrap items-center justify-end gap-2"
            />
            <DialogClose
              aria-label="关闭详情"
              render={<Button variant="outline" size="icon-sm" />}
            >
              <X aria-hidden="true" />
            </DialogClose>
          </div>
        </header>
        <PluginDetail {...detail} actionsTarget={actionsTarget} insideDialog />
      </DialogContent>
    </Dialog>
  );
}
