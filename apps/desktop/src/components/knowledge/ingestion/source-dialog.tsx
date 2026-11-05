"use client";

import { useState } from "react";
import { FileUpIcon, InfoIcon, PlusIcon } from "lucide-react";
import { UrlDialog } from "./url-dialog";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog";
import type { KnowledgeIngestionPolicy } from "@/lib/api-server/knowledge-contract";

export function SourceDialog({
  policy,
  onPickFiles,
  onAddUrl,
  disabled = false,
}: {
  policy: KnowledgeIngestionPolicy | null;
  onPickFiles: () => Promise<void>;
  onAddUrl: (url: string) => Promise<void>;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false),
    [pending, setPending] = useState(false),
    [error, setError] = useState<string | null>(null);
  async function pick() {
    setPending(true);
    setError(null);
    try {
      await onPickFiles();
      setOpen(false);
    } catch {
      setError("文件选择或提交失败，请重试");
    } finally {
      setPending(false);
    }
  }
  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        if (!pending) setOpen(value);
      }}
    >
      <DialogTrigger render={<Button disabled={disabled} />}>
        <PlusIcon data-icon="inline-start" />
        添加来源
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>添加来源</DialogTitle>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          <Button
            variant="outline"
            className="h-24 flex-col gap-3"
            disabled={pending || !policy}
            onClick={() => void pick()}
          >
            <FileUpIcon />
            选择本地文件
          </Button>
          <UrlDialog
            disabled={pending || !policy}
            onSubmit={async (url) => {
              await onAddUrl(url);
              setOpen(false);
            }}
          />
        </div>
        <Alert variant="info">
          <InfoIcon />
          <AlertTitle>来源将由外部 AI 服务处理</AlertTitle>
          <AlertDescription>
            源数据发送至 MinerU；文本发送至 OpenAI；视觉输入经 OpenRouter 发送至
            Google。索引与保留产物存放在本机。
          </AlertDescription>
        </Alert>
        {policy ? (
          <p className="text-body-small wrap-anywhere text-muted-foreground">
            支持 {policy.acceptedExtensions.join("、")}。单次最多{" "}
            {policy.maxFilesPerSelection} 个文件；本地来源上限{" "}
            {new Intl.NumberFormat("zh-CN").format(
              policy.maxLocalSourceBytes / 1024 / 1024,
            )}{" "}
            MB。
          </p>
        ) : (
          <div role="status" aria-label="正在读取支持格式" aria-busy="true">
            <Skeleton className="h-4 w-3/4" />
          </div>
        )}
        {error ? <FieldError>{error}</FieldError> : null}
        <DialogFooter>
          <DialogClose render={<Button variant="outline" disabled={pending} />}>
            关闭
          </DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
