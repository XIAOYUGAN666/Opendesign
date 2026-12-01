"use client";
import { useId, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  Field,
  FieldLabel,
  FieldError,
  FieldGroup,
} from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select";
import type {
  KnowledgeChunkContent,
  KnowledgeChunkView,
  KnowledgeChunkMutationCommand,
} from "@/features/knowledge/knowledge-contract";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import { pickKnowledgeChunkImage } from "@/features/knowledge/desktop-client";
import { ChunkContent, KIND_LABELS } from "./chunk-content";
import { cn } from "@/lib/utils";

const names: Record<string, string> = {
  text: "内容",
  html: "表格 / 图表 HTML",
  latex: "LaTeX",
  caption: "图注",
  footnotes: "脚注",
  recognized_text: "识别文字",
  language: "代码语言",
};
const camel = (value: string) =>
  value === "recognized_text" ? "recognizedText" : value;
function initial(kind: keyof typeof KIND_LABELS): KnowledgeChunkContent {
  switch (kind) {
    case "text_chunk":
      return { kind, text: "", structure: [] };
    case "code":
      return { kind, text: "" };
    case "auxiliary":
      return { kind, text: "", role: "page_footnote" };
    case "image":
      return { kind, assetIds: [] };
    case "chart":
      return { kind, assetIds: [], html: "" };
    case "table":
      return { kind, assetIds: [], html: "" };
    case "formula":
      return { kind, latex: "", assetIds: [] };
  }
}
export function ChunkEditorDialog({
  client,
  baseId,
  documentId,
  versionId,
  chunk,
  content: original,
  onClose,
  onSubmit,
}: {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
  chunk?: KnowledgeChunkView;
  content?: KnowledgeChunkContent;
  onClose: () => void;
  onSubmit: (command: KnowledgeChunkMutationCommand) => Promise<void>;
}) {
  const [content, setContent] = useState<KnowledgeChunkContent>(
      original ?? initial("text_chunk"),
    ),
    [enabled, setEnabled] = useState(chunk?.enabled ?? true),
    [pending, setPending] = useState(false),
    [error, setError] = useState<string | null>(null),
    [intake, setIntake] = useState<string | null>(null);
  const [chunkId] = useState(() => chunk?.chunkId ?? crypto.randomUUID());
  const id = useId();
  const fields = chunk
    ? (chunk.editableFields ?? [])
    : content.kind === "image"
      ? []
      : content.kind === "formula"
        ? ["latex"]
        : content.kind === "table" || content.kind === "chart"
          ? ["html"]
          : content.kind === "code"
            ? ["text", "language"]
            : ["text"];
  async function save() {
    setPending(true);
    setError(null);
    try {
      const data = content as unknown as Record<string, unknown>;
      const command: KnowledgeChunkMutationCommand = chunk
        ? {
            action: "patch",
            patch: {
              chunkId,
              expectedRevision: chunk.revision,
              fields: Object.fromEntries(
                fields.map((field) => {
                  const value = data[camel(field)];
                  return [field, typeof value === "string" ? value : null];
                }),
              ),
            },
          }
        : {
            action: "create",
            create: { chunkId, content, enabled, sourceLinks: [] },
          };
      await onSubmit(command);
      onClose();
    } catch {
      setError("保存失败，草稿已保留。请重试或重新读取当前版本。");
    } finally {
      setPending(false);
    }
  }
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !pending) onClose();
      }}
    >
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-[940px]">
        <DialogHeader>
          <DialogTitle>{chunk ? "编辑分块" : "新增分块"}</DialogTitle>
        </DialogHeader>
        <div className="grid min-h-80 gap-6 md:grid-cols-2">
          <FieldGroup>
            <div className="grid grid-cols-2 gap-3">
              <Field>
                <FieldLabel htmlFor={`${id}-kind`}>内容类型</FieldLabel>
                {chunk ? (
                  <Input
                    id={`${id}-kind`}
                    readOnly
                    value={KIND_LABELS[content.kind]}
                  />
                ) : (
                  <Select
                    disabled={pending}
                    value={content.kind}
                    onValueChange={(kind) => {
                      if (kind) {
                        setContent(initial(kind as keyof typeof KIND_LABELS));
                        setIntake(null);
                      }
                    }}
                  >
                    <SelectTrigger id={`${id}-kind`} aria-label="内容类型">
                      <SelectValue>{KIND_LABELS[content.kind]}</SelectValue>
                    </SelectTrigger>
                    <SelectContent>
                      <SelectGroup>
                        {Object.entries(KIND_LABELS).map(([kind, label]) => (
                          <SelectItem key={kind} value={kind}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectGroup>
                    </SelectContent>
                  </Select>
                )}
              </Field>
              <Field>
                <FieldLabel htmlFor={`${id}-source`}>原文关联</FieldLabel>
                <Input
                  id={`${id}-source`}
                  readOnly
                  value={
                    chunk?.sourceLinks?.length
                      ? [
                          ...new Set(
                            (chunk.sourceLinks ?? []).map((link) =>
                              link.pageIndex === null ||
                              link.pageIndex === undefined
                                ? "无页码"
                                : `第 ${link.pageIndex + 1} 页`,
                            ),
                          ),
                        ].join("、")
                      : "无原文关联"
                  }
                />
              </Field>
            </div>
            {fields.map((field) => (
              <Field key={field} data-invalid={!!error}>
                <FieldLabel htmlFor={`${id}-${field}`}>
                  {names[field] ?? field}
                </FieldLabel>
                <Textarea
                  disabled={pending}
                  id={`${id}-${field}`}
                  className={cn(
                    ["text", "html", "latex"].includes(field)
                      ? "min-h-52"
                      : "min-h-16",
                    (field === "html" ||
                      field === "latex" ||
                      (field === "text" && content.kind === "code")) &&
                      "[font:var(--ds-font-code)]",
                  )}
                  aria-invalid={!!error}
                  value={String(
                    (content as unknown as Record<string, unknown>)[
                      camel(field)
                    ] ?? "",
                  )}
                  onChange={(event) =>
                    setContent((previous) => ({
                      ...previous,
                      [camel(field)]: event.target.value,
                    }))
                  }
                />
              </Field>
            ))}
            {!chunk && content.kind === "image" ? (
              <Button
                variant="outline"
                disabled={pending}
                onClick={async () => {
                  setPending(true);
                  setError(null);
                  try {
                    const asset = await pickKnowledgeChunkImage(
                      baseId,
                      documentId,
                      crypto.randomUUID(),
                    );
                    if (asset) {
                      setContent({ kind: "image", assetIds: [asset.assetId] });
                      setIntake(asset.intakeId);
                    }
                  } catch {
                    setError("图片选择失败，请重试");
                  } finally {
                    setPending(false);
                  }
                }}
              >
                选择图片
              </Button>
            ) : null}
            {error ? <FieldError>{error}</FieldError> : null}
          </FieldGroup>
          <section className="min-w-0 rounded-[var(--ds-radius-large)] bg-muted p-4">
            <p className="mb-4 text-xs text-muted-foreground">内容预览</p>
            <ChunkContent
              content={content}
              client={client}
              baseId={baseId}
              documentId={documentId}
              versionId={intake ?? versionId}
            />
          </section>
        </div>
        <DialogFooter>
          <div className="mr-auto flex items-center gap-2">
            {!chunk ? (
              <Switch
                disabled={pending}
                checked={enabled}
                onCheckedChange={setEnabled}
                aria-label="保存后参与检索"
              />
            ) : null}
            <span className="text-xs text-muted-foreground">
              {chunk ? (chunk.enabled ? "已启用" : "已禁用") : "保存后参与检索"}
            </span>
          </div>
          <Button variant="outline" disabled={pending} onClick={onClose}>
            取消
          </Button>
          <Button
            disabled={pending || (!!chunk && !fields.length)}
            onClick={() => void save()}
          >
            {pending ? "保存中…" : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
