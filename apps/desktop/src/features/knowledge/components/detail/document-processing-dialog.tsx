"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeSchema } from "@/features/knowledge/knowledge-contract";
import { chunkTemplateNames, metadataKinds } from "./knowledge-settings";

type Metadata = KnowledgeSchema<"DocumentMetadataView">;
type Field = KnowledgeSchema<"MetadataField">;

export function DocumentProcessingDialog({
  client,
  baseId,
  documents,
  kind,
  onClose,
}: {
  client: KnowledgeClient;
  baseId: string;
  documents: readonly string[];
  kind: "metadata" | "chunking";
  onClose: () => void;
}) {
  const [rows, setRows] = useState<Metadata[]>();
  const [fields, setFields] = useState<Record<string, Field>>();
  const [field, setField] = useState("");
  const [value, setValue] = useState("");
  const [clear, setClear] = useState(false);
  const [templates, setTemplates] =
    useState<KnowledgeSchema<"DocumentChunkingView">>();
  const [template, setTemplate] =
    useState<KnowledgeSchema<"DocumentChunkingView">["template"]>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const identifiers = documents.join(",");
  useEffect(() => {
    const controller = new AbortController();
    const ids = identifiers.split(",").filter(Boolean);
    if (kind === "chunking" && ids.length === 1) {
      void client
        .getDocumentChunking(baseId, ids[0], controller.signal)
        .then((view) => {
          if (!controller.signal.aborted) {
            setTemplates(view);
            setTemplate(view.template);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted) setError("切分设置读取失败。");
        });
    } else {
      void Promise.all([
        client.getEnrichment(baseId, controller.signal),
        Promise.all(
          ids.map((doc) =>
            client.getDocumentMetadata(baseId, doc, controller.signal),
          ),
        ),
      ])
        .then(([plan, metadata]) => {
          if (!controller.signal.aborted) {
            setFields(plan.metadata_fields ?? {});
            setRows(metadata);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted) setError("文档元数据读取失败。");
        });
    }
    return () => controller.abort();
  }, [baseId, client, identifiers, kind]);

  function choose(name: string) {
    setField(name);
    setClear(false);
    const current = rows?.length === 1 ? rows[0].values[name] : undefined;
    setValue(
      current === undefined
        ? ""
        : Array.isArray(current)
          ? current.join(", ")
          : String(current),
    );
  }

  async function save() {
    setBusy(true);
    setError("");
    try {
      if (kind === "chunking" && templates) {
        await client.setDocumentChunking(baseId, documents[0], { template });
      } else if (rows && fields?.[field]) {
        const type = fields[field].kind;
        let converted: KnowledgeSchema<"DocumentMetadataPatch">["values"][string] =
          value.trim();
        if (clear) converted = null;
        else if (type === "number" || type === "integer") {
          converted = Number(value);
          if (
            !Number.isFinite(converted) ||
            (type === "integer" && !Number.isInteger(converted))
          )
            throw new Error("Invalid value");
        } else if (type === "boolean") converted = value === "true";
        else if (type === "text_list")
          converted = value
            .split(",")
            .map((part) => part.trim())
            .filter(Boolean);
        const values = { [field]: converted };
        if (rows.length === 1) {
          await client.patchDocumentMetadata(baseId, rows[0].documentId, {
            values,
            expectedRevision: rows[0].revision,
          });
        } else {
          await client.patchBatchMetadata(baseId, {
            documents: rows.map((row) => ({
              documentId: row.documentId,
              expectedRevision: row.revision,
              values,
            })),
          });
        }
      }
      onClose();
    } catch {
      setError("保存失败，请检查值或重新打开后再试。");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busy) onClose();
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {kind === "chunking"
              ? "文档切分模板"
              : documents.length > 1
                ? `编辑 ${documents.length} 篇文档的元数据`
                : "编辑文档元数据"}
          </DialogTitle>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          {kind === "chunking" && templates ? (
            <>
              <label className="grid gap-2">
                切分模板
                <select
                  className="rounded-md border bg-background p-2"
                  value={template ?? ""}
                  onChange={(event) =>
                    setTemplate((event.target.value || null) as typeof template)
                  }
                >
                  <option value="">使用自动分派或知识库默认模板</option>
                  {templates.compatible.map((name) => (
                    <option key={name} value={name}>
                      {chunkTemplateNames[name]}
                    </option>
                  ))}
                </select>
              </label>
              <p className="text-sm text-muted-foreground">
                已发布文档需要重新处理才能应用新模板。
              </p>
            </>
          ) : null}
          {kind === "metadata" && fields && rows ? (
            <>
              {Object.keys(fields).length ? (
                <>
                  <label className="grid gap-2">
                    字段
                    <select
                      className="rounded-md border bg-background p-2"
                      value={field}
                      required
                      onChange={(event) => choose(event.target.value)}
                    >
                      <option value="">选择字段</option>
                      {Object.entries(fields).map(([name, item]) => (
                        <option key={name} value={name}>
                          {name} · {metadataKinds[item.kind]}
                        </option>
                      ))}
                    </select>
                  </label>
                  {field ? (
                    <>
                      {fields[field].kind === "boolean" ? (
                        <select
                          aria-label="字段值"
                          className="rounded-md border bg-background p-2"
                          required
                          disabled={clear}
                          value={value}
                          onChange={(event) => setValue(event.target.value)}
                        >
                          <option value="">选择</option>
                          <option value="true">是</option>
                          <option value="false">否</option>
                        </select>
                      ) : (
                        <Input
                          aria-label="字段值"
                          placeholder={
                            fields[field].kind === "text_list"
                              ? "用逗号分隔"
                              : "字段值"
                          }
                          type={fields[field].kind === "date" ? "date" : "text"}
                          required
                          disabled={clear}
                          value={value}
                          onChange={(event) => setValue(event.target.value)}
                        />
                      )}
                      <label className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={clear}
                          onChange={(event) => setClear(event.target.checked)}
                        />
                        移除手动值
                      </label>
                    </>
                  ) : null}
                </>
              ) : (
                <p>先在知识库配置中添加元数据字段。</p>
              )}
            </>
          ) : null}
          {!templates && !rows && !error ? (
            <div
              role="status"
              aria-label="正在读取配置"
              aria-busy="true"
              className="space-y-2"
            >
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-9" />
            </div>
          ) : null}
          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={onClose}
            >
              取消
            </Button>
            <Button
              type="submit"
              disabled={
                busy ||
                (kind === "chunking"
                  ? !templates
                  : !rows || !field || (!clear && !value.trim()))
              }
            >
              保存
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
