"use client";

import { useEffect, useRef, useState } from "react";
import { useOptionalAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { getConnectionAvailability } from "@/lib/backend/lifecycle/connection-availability";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  KnowledgeSearchError,
  searchKnowledge,
  type KnowledgeSearchHit,
  type KnowledgeSearchRequest,
  type KnowledgeSearchResult,
} from "@/features/knowledge/knowledge-search-client";
import {
  formatKnowledgeLocation,
  safeKnowledgeText,
} from "@/features/knowledge/components/shared/source-location";

type Props = {
  baseId?: string;
  diagnostics?: boolean;
  onOpen: (hit: KnowledgeSearchHit) => void;
};

const modes = [
  ["hybrid", "混合检索"],
  ["lexical", "BM25 全文"],
  ["semantic", "语义检索"],
] as const;

export function KnowledgeSearchPanel({ baseId, diagnostics, onOpen }: Props) {
  const availability = getConnectionAvailability(
    useOptionalAgentServerRuntime(),
  );
  const connection =
    availability.phase === "ready" ? availability.connection : null;
  const [query, setQuery] = useState("");
  const [mode, setMode] =
    useState<NonNullable<KnowledgeSearchRequest["mode"]>>("hybrid");
  const [group, setGroup] = useState(false);
  const [limit, setLimit] = useState(12);
  const [threshold, setThreshold] = useState("");
  const [languages, setLanguages] = useState("");
  const [metadataField, setMetadataField] = useState("");
  const [metadataValue, setMetadataValue] = useState("");
  const [metadataKind, setMetadataKind] = useState<
    "text" | "number" | "integer" | "boolean" | "date" | "text_list"
  >("text");
  const [result, setResult] = useState<KnowledgeSearchResult>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(
    () => () => active.current?.abort(),
    [connection, baseId, diagnostics],
  );

  async function search() {
    if (!query.trim() || !connection) return;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError("");
    setResult(undefined);
    const numeric = metadataKind === "number" || metadataKind === "integer";
    const value = numeric
      ? Number(metadataValue)
      : metadataKind === "boolean"
        ? metadataValue === "true"
        : metadataValue;
    try {
      const response = await searchKnowledge(
        connection,
        diagnostics ? "diagnostics" : "search",
        {
          query: query.trim(),
          mode,
          group_by_document: group,
          limit,
          minimum_score: threshold ? Number(threshold) : null,
          target: baseId ? { knowledge_base_ids: [baseId] } : {},
          cross_languages: languages
            .split(",")
            .map((lang) => lang.trim())
            .filter(Boolean),
          metadata: metadataField
            ? {
                groups: [
                  [
                    {
                      field: metadataField,
                      kind: metadataKind,
                      operator: "eq",
                      value,
                    },
                  ],
                ],
              }
            : null,
        },
        controller.signal,
      );
      if (!controller.signal.aborted) setResult(response);
    } catch (failure) {
      if (!controller.signal.aborted)
        setError(
          failure instanceof KnowledgeSearchError &&
            failure.category === "translation_unconfigured"
            ? "跨语言检索需要先配置翻译模型。"
            : "检索未完成，请重试。",
        );
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return (
    <div className="grid min-h-0 flex-1 gap-5 overflow-auto lg:grid-cols-[minmax(17rem,0.8fr)_minmax(0,1.6fr)]">
      <form
        className="flex flex-col gap-4 rounded-lg border p-4"
        onSubmit={(event) => {
          event.preventDefault();
          void search();
        }}
      >
        <label className="grid gap-1.5">
          检索问题
          <textarea
            required
            maxLength={2000}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="min-h-24 rounded-md border bg-background p-2"
          />
        </label>
        <label className="grid gap-1.5">
          检索方式
          <select
            className="rounded-md border bg-background p-2"
            value={mode}
            onChange={(event) => setMode(event.target.value as typeof mode)}
          >
            {modes.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {diagnostics ? (
          <>
            <div className="grid grid-cols-2 gap-2">
              <label>
                返回条数
                <Input
                  type="number"
                  min={1}
                  max={100}
                  value={limit}
                  onChange={(event) => setLimit(Number(event.target.value))}
                  required
                />
              </label>
              <label>
                最低检索分数
                <Input
                  type="number"
                  step="any"
                  value={threshold}
                  onChange={(event) => setThreshold(event.target.value)}
                />
              </label>
            </div>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={group}
                onChange={(event) => setGroup(event.target.checked)}
              />
              每份文档保留一个代表结果
            </label>
          </>
        ) : null}
        <label className="grid gap-1.5">
          跨语言搜索
          <Input
            placeholder="用逗号分隔目标语言"
            value={languages}
            onChange={(event) => setLanguages(event.target.value)}
          />
        </label>
        <fieldset className="grid gap-2 border-t pt-2">
          <legend>元数据筛选</legend>
          <Input
            aria-label="元数据字段"
            placeholder="字段名"
            value={metadataField}
            onChange={(event) => setMetadataField(event.target.value)}
          />
          {metadataField ? (
            <div className="flex gap-2">
              <select
                aria-label="元数据类型"
                className="rounded-md border bg-background p-1"
                value={metadataKind}
                onChange={(event) => {
                  setMetadataKind(event.target.value as typeof metadataKind);
                  setMetadataValue("");
                }}
              >
                <option value="text">文本</option>
                <option value="integer">整数</option>
                <option value="number">数字</option>
                <option value="boolean">布尔</option>
                <option value="date">日期</option>
                <option value="text_list">词条列表</option>
              </select>
              {metadataKind === "boolean" ? (
                <select
                  aria-label="字段值"
                  required
                  className="rounded-md border bg-background p-1"
                  value={metadataValue}
                  onChange={(event) => setMetadataValue(event.target.value)}
                >
                  <option value="">选择</option>
                  <option value="true">是</option>
                  <option value="false">否</option>
                </select>
              ) : (
                <Input
                  aria-label="字段值"
                  type={metadataKind === "date" ? "date" : "text"}
                  required
                  value={metadataValue}
                  onChange={(event) => setMetadataValue(event.target.value)}
                />
              )}
            </div>
          ) : null}
        </fieldset>
        <Button type="submit" disabled={busy || !connection || !query.trim()}>
          {busy ? "检索中…" : "运行检索"}
        </Button>
        {availability.phase === "unavailable" ? (
          <p role="status" className="text-sm text-muted-foreground">
            暂时无法检索。
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}
      </form>
      <section aria-label="检索结果" className="min-w-0 rounded-lg border p-4">
        <h2 className="[font:var(--ds-font-heading-small)]">
          检索结果 {result?.result.hits.length ?? ""}
        </h2>
        {diagnostics && result ? (
          <p className="mt-2 text-sm text-muted-foreground">
            快照 {result.timings_ms.snapshot} ms · 翻译{" "}
            {result.timings_ms.translation} ms · 元数据{" "}
            {result.timings_ms.metadata} ms · 召回 {result.timings_ms.retrieval}{" "}
            ms · 总计 {result.timings_ms.total} ms
          </p>
        ) : null}
        {result?.result.status === "unavailable" ? (
          <p role="status">检索服务暂不可用。</p>
        ) : null}
        {result?.result.status === "partial" ? (
          <p role="status">部分知识库检索未完成。</p>
        ) : null}
        {result?.result.status === "complete" && !result.result.hits.length ? (
          <p role="status">未找到匹配的切块。</p>
        ) : null}
        <ol className="mt-3 space-y-3">
          {result?.result.hits.map((hit, rank) => (
            <li className="rounded-md border p-3" key={hit.point_id}>
              <Button
                className="h-auto whitespace-normal p-0 text-left"
                variant="link"
                onClick={() => onOpen(hit)}
              >
                {safeKnowledgeText(hit.document_name)}
              </Button>
              <p className="text-sm text-muted-foreground">
                第 {rank + 1} 条
                {diagnostics && hit.score != null
                  ? ` · ${hit.score.toFixed(4)}`
                  : ""}
                {hit.source_locations?.map(
                  (location) => ` · ${formatKnowledgeLocation(location)}`,
                )}
              </p>
              <p className="mt-1 whitespace-pre-wrap break-words text-sm">
                {safeKnowledgeText(hit.excerpt ?? "")}
              </p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
