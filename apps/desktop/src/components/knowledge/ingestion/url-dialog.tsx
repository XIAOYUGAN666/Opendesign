"use client";

import { useState } from "react";
import { LinkIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";

export function UrlDialog({
  onSubmit,
  disabled = false,
}: {
  readonly onSubmit: (url: string) => Promise<void>;
  readonly disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    let parsed: URL;
    try {
      parsed = new URL(url.trim());
    } catch {
      setError("请输入有效的 HTTPS 地址");
      return;
    }
    if (parsed.protocol !== "https:" || parsed.username || parsed.password) {
      setError("只接受无需登录的公开 HTTPS 地址");
      return;
    }
    setPending(true);
    setError(null);
    try {
      await onSubmit(parsed.href);
      setOpen(false);
      setUrl("");
    } catch {
      setError("提交失败，请检查地址后重试");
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
      <DialogTrigger
        render={
          <Button
            disabled={disabled}
            variant="outline"
            className="h-24 flex-col gap-3"
          />
        }
      >
        <LinkIcon />
        添加网页链接
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>添加网页链接</DialogTitle>
          <DialogDescription>
            每次提交一个公开 HTTPS 文件或页面。
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit}>
          <FieldGroup>
            <Field data-invalid={!!error}>
              <FieldLabel htmlFor="knowledge-url">HTTPS 地址</FieldLabel>
              <Input
                id="knowledge-url"
                name="url"
                type="url"
                inputMode="url"
                autoComplete="url"
                disabled={pending}
                placeholder="https://example.com/document.pdf…"
                value={url}
                onChange={(event) => setUrl(event.target.value)}
                aria-invalid={!!error}
              />
              <FieldDescription>
                不使用登录会话、不抓取整站，也不能保证支持所有动态页面。
              </FieldDescription>
              {error ? <FieldError>{error}</FieldError> : null}
            </Field>
          </FieldGroup>
          <DialogFooter className="mt-4">
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={() => setOpen(false)}
            >
              取消
            </Button>
            <Button disabled={pending} type="submit">
              {pending ? "提交中…" : "开始处理"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
