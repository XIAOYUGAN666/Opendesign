"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import type {
  KnowledgeBaseDetail,
  KnowledgeSchema,
} from "@/features/knowledge/knowledge-contract";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";

export const chunkTemplateNames = {
  general: "通用",
  token: "按长度",
  laws: "法规",
  book: "书籍",
  paper: "论文",
  manual: "手册",
  table: "表格",
  qa: "问答",
  presentation: "演示文稿",
  picture: "图片",
  one: "整篇",
} satisfies Record<
  NonNullable<KnowledgeSchema<"DocumentChunkingView">["template"]>,
  string
>;

export const compilationNames = {
  page_index: "文档大纲",
  tree: "知识树",
  graph: "知识图谱",
  mindmap: "思维导图",
  timeline: "时间线",
  wiki: "Wiki",
  claims: "编译陈述",
} satisfies Record<KnowledgeSchema<"CompilationTemplate">["kind"], string>;

export const metadataKinds = {
  text: "文本",
  number: "数值",
  integer: "整数",
  boolean: "布尔",
  date: "日期",
  text_list: "文本列表",
} satisfies Record<KnowledgeSchema<"MetadataField">["kind"], string>;

const features = {
  keywords: "关键词",
  questions: "问题",
  metadata: "文档元数据",
  summary: "摘要",
  tags: "标签",
  visual_description: "视觉描述",
} as const;
type Feature = keyof typeof features;
const control = "rounded-md border bg-background p-2";

export function KnowledgeSettings({
  client,
  base,
  onChange,
}: {
  client: KnowledgeClient;
  base: KnowledgeBaseDetail;
  onChange: () => Promise<unknown>;
}) {
  const [enrichment, setEnrichment] =
    useState<KnowledgeSchema<"EnrichmentPlan">>();
  const [compilation, setCompilation] =
    useState<KnowledgeSchema<"CompilationPlan">>();
  const [index, setIndex] = useState<KnowledgeSchema<"IndexProfileView">>();
  const [profile, setProfile] =
    useState<KnowledgeSchema<"KnowledgeIndexProfile">>();
  const [template, setTemplate] = useState(base.chunkTemplate ?? "general");
  const [newField, setNewField] = useState("");
  const [newKind, setNewKind] =
    useState<KnowledgeSchema<"MetadataField">["kind"]>("text");
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([
      client.getEnrichment(base.id, controller.signal),
      client.getCompilation(base.id, controller.signal),
      client.getIndexProfile(base.id, controller.signal),
    ])
      .then(([options, compiler, vector]) => {
        if (controller.signal.aborted) return;
        setEnrichment(options);
        setCompilation(compiler);
        setIndex(vector);
        setProfile(vector.requested ?? vector.active);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFeedback("配置读取失败。");
      });
    return () => controller.abort();
  }, [client, base.id, retry]);

  useEffect(() => {
    const job = index?.rebuildId;
    if (!job || (index.state !== "queued" && index.state !== "running")) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      void client
        .getIndexProfile(base.id, controller.signal, job)
        .then((next) => {
          if (controller.signal.aborted) return;
          setIndex(next);
          if (next.state === "applied") setProfile(next.active);
        })
        .catch(() => {
          if (!controller.signal.aborted) setFeedback("向量重建状态暂不可读。");
        });
    }, 1600);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [base.id, client, index]);

  async function save(action: () => Promise<unknown>) {
    setBusy(true);
    setFeedback("");
    try {
      await action();
      setFeedback("配置已保存。");
    } catch {
      setFeedback("配置保存失败，请检查字段和值。");
    } finally {
      setBusy(false);
    }
  }

  if (!enrichment || !compilation || !index || !profile)
    return feedback ? (
      <div role="alert">
        {feedback}{" "}
        <Button
          variant="link"
          onClick={() => {
            setFeedback("");
            setRetry(retry + 1);
          }}
        >
          重试
        </Button>
      </div>
    ) : (
      <div
        role="status"
        aria-label="正在读取知识库配置"
        aria-busy="true"
        className="space-y-3"
      >
        <Skeleton className="h-6 w-36" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
      </div>
    );
  const templates = compilation.templates ?? [];
  function changeFeature(feature: Feature, enabled: boolean) {
    setEnrichment(
      (previous) =>
        previous && {
          ...previous,
          [feature]: { ...previous[feature], enabled },
        },
    );
  }

  return (
    <div className="space-y-5 overflow-auto">
      {feedback ? (
        <p role="status" className="text-sm">
          {feedback}
        </p>
      ) : null}
      <section className="space-y-3 rounded-lg border p-4">
        <h2 className="[font:var(--ds-font-heading-small)]">切分模板</h2>
        <label className="grid max-w-md gap-2">
          知识库默认模板
          <select
            className={control}
            value={template}
            onChange={(event) =>
              setTemplate(event.target.value as typeof template)
            }
          >
            {Object.entries(chunkTemplateNames).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() =>
            void save(async () => {
              await client.patchKnowledgeBase(base.id, {
                chunkTemplate: template,
              });
              await onChange();
            })
          }
        >
          保存切分设置
        </Button>
      </section>
      <section className="space-y-3 rounded-lg border p-4">
        <h2 className="[font:var(--ds-font-heading-small)]">内容增强</h2>
        <div className="grid gap-2 md:grid-cols-2">
          {(Object.keys(features) as Feature[]).map((feature) => (
            <label key={feature} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={enrichment[feature]?.enabled ?? false}
                onChange={(event) =>
                  changeFeature(feature, event.target.checked)
                }
              />
              {features[feature]}
            </label>
          ))}
        </div>
        {enrichment.tags?.enabled ? (
          <label className="grid gap-2">
            标签来源
            <Input
              value={(enrichment.tag_source ?? []).join(",")}
              onChange={(event) =>
                setEnrichment({
                  ...enrichment,
                  tag_source: event.target.value.split(","),
                })
              }
            />
          </label>
        ) : null}
        <fieldset className="space-y-2 rounded-md border p-3">
          <legend>元数据字段</legend>
          <ul className="space-y-2">
            {Object.entries(enrichment.metadata_fields ?? {}).map(
              ([name, field]) => (
                <li key={name} className="flex items-center gap-2">
                  <span>
                    {name} · {metadataKinds[field.kind]}
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      const fields = { ...enrichment.metadata_fields };
                      delete fields[name];
                      setEnrichment({ ...enrichment, metadata_fields: fields });
                    }}
                  >
                    删除字段
                  </Button>
                </li>
              ),
            )}
          </ul>
          <div className="flex flex-wrap gap-2">
            <Input
              className="w-44"
              aria-label="元数据字段名"
              value={newField}
              onChange={(event) => setNewField(event.target.value)}
            />
            <select
              className={control}
              aria-label="字段类型"
              value={newKind}
              onChange={(event) =>
                setNewKind(event.target.value as typeof newKind)
              }
            >
              {Object.entries(metadataKinds).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
            <Button
              variant="outline"
              disabled={
                !/^[\p{L}\p{N}_-]{1,64}$/u.test(newField) ||
                newField in (enrichment.metadata_fields ?? {})
              }
              onClick={() => {
                setEnrichment({
                  ...enrichment,
                  metadata_fields: {
                    ...enrichment.metadata_fields,
                    [newField]: { kind: newKind },
                  },
                });
                setNewField("");
              }}
            >
              添加字段
            </Button>
          </div>
        </fieldset>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() =>
            void save(async () => {
              setEnrichment(
                await client.setEnrichment(base.id, {
                  ...enrichment,
                  tag_source: enrichment.tag_source
                    ?.map((value) => value.trim())
                    .filter(Boolean),
                }),
              );
            })
          }
        >
          保存增强设置
        </Button>
      </section>
      <section className="space-y-3 rounded-lg border p-4">
        <h2 className="[font:var(--ds-font-heading-small)]">知识编译</h2>
        <div className="grid gap-2 md:grid-cols-2">
          {(
            Object.keys(
              compilationNames,
            ) as KnowledgeSchema<"CompilationTemplate">["kind"][]
          ).map((kind) => (
            <label key={kind} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={templates.some((item) => item.kind === kind)}
                onChange={(event) =>
                  setCompilation({
                    ...compilation,
                    templates: event.target.checked
                      ? [...templates, { kind }]
                      : templates.filter((item) => item.kind !== kind),
                  })
                }
              />
              {compilationNames[kind]}
            </label>
          ))}
        </div>
        <p className="text-sm text-muted-foreground">
          保存后应用于后续入库。可在文件列表选择已发布文档重新处理。
        </p>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() =>
            void save(async () => {
              setCompilation(await client.setCompilation(base.id, compilation));
            })
          }
        >
          保存编译设置
        </Button>
      </section>
      <section className="space-y-3 rounded-lg border p-4">
        <h2 className="[font:var(--ds-font-heading-small)]">向量索引</h2>
        <label className="grid max-w-md gap-2">
          向量输入
          <select
            className={control}
            value={profile.vector_input ?? "body"}
            onChange={(event) =>
              setProfile({
                ...profile,
                vector_input: event.target.value as typeof profile.vector_input,
              })
            }
          >
            <option value="body">正文</option>
            <option value="questions" disabled={!enrichment.questions?.enabled}>
              问题
            </option>
            <option value="summary" disabled={!enrichment.summary?.enabled}>
              摘要
            </option>
          </select>
        </label>
        <div className="grid gap-2 md:grid-cols-2">
          <label>
            向量模型
            <Input
              value={profile.encoding?.model ?? ""}
              onChange={(event) =>
                setProfile({
                  ...profile,
                  encoding: { ...profile.encoding, model: event.target.value },
                })
              }
            />
          </label>
          <label>
            维度
            <Input
              type="number"
              min={1}
              value={profile.encoding?.dimensions ?? 2048}
              onChange={(event) =>
                setProfile({
                  ...profile,
                  encoding: {
                    ...profile.encoding,
                    dimensions: Number(event.target.value),
                  },
                })
              }
            />
          </label>
        </div>
        {index.state === "queued" || index.state === "running" ? (
          <p role="status">整库向量重建中，查询使用当前已发布索引。</p>
        ) : null}
        {index.state === "failed" ? (
          <p role="status">向量重建失败，可以重新提交。</p>
        ) : null}
        <Button
          variant="outline"
          disabled={
            busy ||
            !profile.encoding?.model ||
            index.state === "running" ||
            index.state === "queued"
          }
          onClick={() =>
            void save(async () => {
              setIndex(await client.setIndexProfile(base.id, profile));
            })
          }
        >
          保存向量设置
        </Button>
      </section>
    </div>
  );
}
