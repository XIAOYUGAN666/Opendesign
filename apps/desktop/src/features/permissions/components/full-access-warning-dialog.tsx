"use client";

import {
  FolderIcon,
  GlobeIcon,
  TriangleAlertIcon,
  WrenchIcon,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/spinner";

export type FullAccessWarningDialogProps = {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly onConfirm: () => void;
  readonly confirming?: boolean;
};

const accessDetails = [
  { icon: FolderIcon, title: "项目文件", description: "读取和修改项目文件。" },
  {
    icon: WrenchIcon,
    title: "已启用的工具",
    description: "按工具设置自动运行或询问。",
  },
  { icon: GlobeIcon, title: "互联网", description: "访问网站和发送数据。" },
] as const;

export function FullAccessWarningDialog({
  open,
  onOpenChange,
  onConfirm,
  confirming = false,
}: FullAccessWarningDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="max-h-[calc(100dvh-2rem)] gap-0 overflow-y-auto p-0"
        showCloseButton={!confirming}
      >
        <div className="flex flex-col gap-4 p-5 sm:p-6">
          <DialogHeader className="gap-3">
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[var(--ds-background-danger)] text-[var(--ds-icon-danger)]">
                <TriangleAlertIcon aria-hidden="true" className="size-5" />
              </span>
              <div className="flex min-w-0 flex-col gap-2">
                <DialogTitle>开启完全访问？</DialogTitle>
                <DialogDescription>
                  允许使用这台电脑上的文件、运行命令并访问网络。
                </DialogDescription>
              </div>
            </div>
          </DialogHeader>

          <ul
            aria-label="可用权限"
            className="bg-muted/50 divide-y overflow-hidden rounded-xl border"
          >
            {accessDetails.map(({ icon: Icon, title, description }) => (
              <li key={title} className="flex items-start gap-3 px-3 py-2.5">
                <Icon
                  aria-hidden="true"
                  className="text-muted-foreground mt-0.5 size-4 shrink-0"
                />
                <div className="min-w-0">
                  <p className="text-sm font-medium">{title}</p>
                  <p className="text-muted-foreground text-xs leading-4">
                    {description}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <DialogFooter className="mx-0 mb-0 flex-row justify-end gap-2 px-5 py-3 sm:px-6">
          <Button
            type="button"
            variant="outline"
            disabled={confirming}
            onClick={() => onOpenChange(false)}
          >
            取消
          </Button>
          <Button
            type="button"
            variant="destructive"
            disabled={confirming}
            aria-label="开启"
            onClick={onConfirm}
          >
            {confirming && <Spinner data-icon="inline-start" />}
            开启
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
