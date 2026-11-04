"use client";

import { useState, useId } from "react";
import { PlusIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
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
  open: controlledOpen,
  onOpenChange,
}: {
  readonly mode?: "create" | "rename";
  readonly initialName?: string;
  readonly onSubmit: (name: string) => Promise<void>;
  readonly open?: boolean;
  readonly onOpenChange?: (open: boolean) => void;
}) {
  const [internalOpen, setInternalOpen] = useState(false);
  const open = controlledOpen ?? internalOpen;
  const setOpen = (value: boolean) => {
    setInternalOpen(value);
    onOpenChange?.(value);
  };
  const inputId = useId();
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
      {controlledOpen === undefined ? (
        <DialogTrigger
          render={
            <Button
              size="default"
              variant={mode === "create" ? "default" : "outline"}
            />
          }
        >
          {mode === "create" ? <PlusIcon data-icon="inline-start" /> : null}
          {label}
        </DialogTrigger>
      ) : null}
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{label}</DialogTitle>
        </DialogHeader>
        <form onSubmit={submit}>
          <FieldGroup>
            <Field data-invalid={!!error}>
              <FieldLabel htmlFor={inputId}>名称</FieldLabel>
              <Input
                id={inputId}
                name="name"
                autoComplete="off"
                maxLength={120}
                value={name}
                onChange={(event) => setName(event.target.value)}
                aria-invalid={!!error}
              />
              {error ? <FieldError>{error}</FieldError> : null}
            </Field>
          </FieldGroup>
          <DialogFooter className="mt-4">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
              disabled={pending}
            >
              取消
            </Button>
            <Button disabled={pending} type="submit">
              {pending ? "保存中…" : "保存"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
