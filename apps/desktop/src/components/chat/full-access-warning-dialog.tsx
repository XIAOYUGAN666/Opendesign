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
                  完全访问权限会让新运行按需使用联网执行环境，并自动执行已注册、已规范化且受工作区边界约束的动作。
                  正在运行或等待审批的任务保留原权限。切回其他模式仅影响新运行；如需立即停止联网操作，请先停止相关任务。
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
                <p className="text-sm font-medium">联网执行环境</p>
                <p className="text-muted-foreground text-xs leading-4">
                  为新运行按需提供联网工具执行能力。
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
              新运行中的风险动作不再等待人工或自动审批。保存结果未确认时会重新读取当前设置；读取失败时暂停发送。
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
