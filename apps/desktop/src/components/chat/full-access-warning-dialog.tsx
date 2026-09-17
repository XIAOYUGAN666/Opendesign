"use client";

import {
  CloudIcon,
  FolderLockIcon,
  TriangleAlertIcon,
  WrenchIcon,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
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

export function FullAccessWarningDialog({
  open,
  onOpenChange,
  onConfirm,
  confirming = false,
}: FullAccessWarningDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="gap-0 overflow-hidden p-0 motion-reduce:animate-none motion-reduce:transition-none sm:max-w-xl"
        showCloseButton={!confirming}
      >
        <div className="flex flex-col gap-5 p-6">
          <DialogHeader className="gap-3">
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-destructive/10 text-destructive">
                <TriangleAlertIcon aria-hidden="true" className="size-5" />
              </span>
              <div className="flex min-w-0 flex-col gap-2">
                <DialogTitle className="text-lg">
                  要开启完全访问权限吗？
                </DialogTitle>
                <DialogDescription>
                  完全访问权限会为本次工程任务创建可联网的 E2B
                  沙箱，并自动执行已注册、已规范化且仍受 Workspace
                  边界约束的动作。 它不授予 Windows
                  主机、任意本地文件、未注册工具或密钥访问权限。
                </DialogDescription>
              </div>
            </div>
          </DialogHeader>

          <ul
            aria-label="完全访问权限范围"
            className="bg-muted/50 divide-y overflow-hidden rounded-xl border"
          >
            <li className="flex items-start gap-3 px-4 py-3">
              <CloudIcon
                aria-hidden="true"
                className="text-muted-foreground mt-0.5 size-5 shrink-0"
              />
              <div className="min-w-0">
                <p className="text-sm font-medium">联网 E2B 沙箱</p>
                <p className="text-muted-foreground text-xs leading-4">
                  为本次任务提供可联网的远程执行环境。
                </p>
              </div>
            </li>
            <li className="flex items-start gap-3 px-4 py-3">
              <WrenchIcon
                aria-hidden="true"
                className="text-muted-foreground mt-0.5 size-5 shrink-0"
              />
              <div className="min-w-0">
                <p className="text-sm font-medium">已注册工具</p>
                <p className="text-muted-foreground text-xs leading-4">
                  仅自动调用当前 OpenDesign 已注册且已规范化的工具。
                </p>
              </div>
            </li>
            <li className="flex items-start gap-3 px-4 py-3">
              <FolderLockIcon
                aria-hidden="true"
                className="text-muted-foreground mt-0.5 size-5 shrink-0"
              />
              <div className="min-w-0">
                <p className="text-sm font-medium">Workspace 边界</p>
                <p className="text-muted-foreground text-xs leading-4">
                  文件与操作仍受当前 Workspace 范围约束。
                </p>
              </div>
            </li>
          </ul>

          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden="true" />
            <AlertTitle>请确认风险边界</AlertTitle>
            <AlertDescription>
              风险动作不再等待人工或自动
              reviewer。若远程环境清理状态不确定，切换会保持原权限并停止发送。
            </AlertDescription>
          </Alert>
        </div>

        <DialogFooter className="border-t bg-muted/40 px-6 py-4">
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
            aria-label="确认并切换"
            onClick={onConfirm}
          >
            {confirming ? (
              <Spinner data-icon="inline-start" />
            ) : (
              <TriangleAlertIcon data-icon="inline-start" aria-hidden="true" />
            )}
            确认并切换
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
