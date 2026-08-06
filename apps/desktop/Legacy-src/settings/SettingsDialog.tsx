import { useState, type RefObject } from "react";
import { ArchiveIcon, PaletteIcon, SettingsIcon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { SettingsView } from "./SettingsView";
import { ArchivedThreadsView } from "./ArchivedThreadsView";

type SettingsPage = "appearance" | "archived";

type SettingsDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
};

export function SettingsDialog({
  open,
  onOpenChange,
  returnFocusRef,
}: SettingsDialogProps) {
  const [page, setPage] = useState<SettingsPage>("appearance");
  const handleOpenChange = (nextOpen: boolean) => {
    onOpenChange(nextOpen);
    if (!nextOpen) {
      queueMicrotask(() => returnFocusRef.current?.focus());
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        showCloseButton={false}
        overlayClassName="bg-black/35 backdrop-blur-[2px] dark:bg-black/55"
        className="h-[min(700px,calc(100vh-48px))] w-[min(960px,calc(100vw-48px))] max-w-none grid-cols-1 grid-rows-[auto_minmax(0,1fr)] gap-0 overflow-hidden rounded-2xl border bg-background p-0 shadow-2xl ring-0 sm:grid-cols-[220px_minmax(0,1fr)] sm:grid-rows-1 sm:max-w-none max-sm:h-[calc(100vh-24px)] max-sm:w-[calc(100vw-24px)]"
      >
        <DialogDescription className="sr-only">
          调整 OpenDesign 桌面应用设置。
        </DialogDescription>

        <aside className="border-b bg-chrome p-3 text-chrome-foreground sm:border-b-0 sm:border-r sm:p-4">
          <div className="flex items-center gap-2 px-2 py-2">
            <SettingsIcon className="size-4" aria-hidden="true" />
            <DialogTitle className="text-base font-semibold">设置</DialogTitle>
          </div>
          <nav aria-label="设置导航" className="mt-2">
            <Button
              type="button"
              variant="ghost"
              aria-current={page === "appearance" ? "page" : undefined}
              onClick={() => setPage("appearance")}
              className="h-9 w-full justify-start gap-2 px-3 font-normal aria-[current=page]:bg-chrome-muted"
            >
              <PaletteIcon className="size-4" aria-hidden="true" />
              外观
            </Button>
            <Button
              type="button"
              variant="ghost"
              aria-current={page === "archived" ? "page" : undefined}
              onClick={() => setPage("archived")}
              className="mt-1 h-9 w-full justify-start gap-2 px-3 font-normal aria-[current=page]:bg-chrome-muted"
            >
              <ArchiveIcon className="size-4" aria-hidden="true" />
              已归档任务
            </Button>
          </nav>
        </aside>

        <div className="relative min-h-0 overflow-y-auto bg-background">
          <DialogClose
            render={
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="关闭设置"
                className="absolute right-3 top-3 z-10"
              />
            }
          >
            <XIcon className="size-4" aria-hidden="true" />
          </DialogClose>
          {page === "appearance" ? <SettingsView /> : <ArchivedThreadsView />}
        </div>
      </DialogContent>
    </Dialog>
  );
}
