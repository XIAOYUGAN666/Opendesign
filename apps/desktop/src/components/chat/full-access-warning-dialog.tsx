"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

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
        className="gap-5 p-5 sm:max-w-lg"
        showCloseButton={!confirming}
      >
        <DialogHeader>
          <DialogTitle>确认完全访问权限</DialogTitle>
          <DialogDescription>
            完全访问权限会为本次工程任务创建可联网的 E2B
            沙箱，并自动执行已注册、已规范化且仍受工作区边界约束的动作。
            它不授予 Windows 主机、任意本地文件、未注册工具或密钥访问权限。
          </DialogDescription>
        </DialogHeader>
        <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-foreground">
          风险动作不再等待人工或自动
          reviewer。切换前会终止不兼容的远程执行；清理不确定时，权限将保持原状并停止发送。
        </p>
        <DialogFooter>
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
            onClick={onConfirm}
          >
            {confirming ? "正在切换…" : "确认并切换"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
