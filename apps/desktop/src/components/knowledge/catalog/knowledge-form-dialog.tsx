"use client";

import { useState } from "react";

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
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";

export function KnowledgeFormDialog({
  mode = "create",
  initialName = "",
  onSubmit,
}: {
  readonly mode?: "create" | "rename";
  readonly initialName?: string;
  readonly onSubmit: (name: string) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(initialName);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const label = mode === "create" ? "新建知识库" : "重命名知识库";
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const next = name.trim();
    if (!next) {
      setError("请输入知识库名称");
      return;
    }
    setPending(true);
    setError(null);
    try {
      await onSubmit(next);
      setOpen(false);
    } catch {
      setError("保存失败，请重试");
    } finally {
      setPending(false);
    }
  }
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        render={
          <Button
            size="sm"
            variant={mode === "create" ? "default" : "outline"}
          />
        }
      >
        {label}
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{label}</DialogTitle>
          <DialogDescription>名称用于在目录中识别此知识库。</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit}>
          <FieldGroup>
            <Field data-invalid={!!error}>
              <FieldLabel htmlFor={`knowledge-name-${mode}`}>名称</FieldLabel>
              <Input
                id={`knowledge-name-${mode}`}
                name="name"
                autoComplete="off"
                value={name}
                onChange={(event) => setName(event.target.value)}
                aria-invalid={!!error}
              />
              {error ? <FieldError>{error}</FieldError> : null}
            </Field>
          </FieldGroup>
          <DialogFooter className="mt-4">
            <Button disabled={pending} type="submit">
              {pending ? "保存中…" : "保存"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
