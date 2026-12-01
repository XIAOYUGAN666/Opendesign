"use client";

import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeSchema } from "@/features/knowledge/knowledge-contract";
import {
  formatKnowledgeLocation,
  safeKnowledgeText,
} from "@/features/knowledge/components/shared/source-location";

export function ArtifactSkeleton({
  label,
  count = 1,
}: {
  label: string;
  count?: number;
}) {
  return (
    <div
      role="status"
      aria-label={label}
      aria-busy="true"
      className="space-y-3"
    >
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="space-y-3 rounded-md border bg-card p-3">
          <Skeleton className="h-5 w-2/5" />
          <Skeleton className="h-3 w-4/5" />
          <Skeleton className="h-3 w-3/5" />
        </div>
      ))}
    </div>
  );
}

type Source = KnowledgeSchema<"CompilationSource">;
type Kind = KnowledgeSchema<"LibraryArtifactSummary">["kind"];
const labels: Record<Kind, string> = {
  wiki: "Wiki",
  navigation: "知识树",
  graph: "知识图谱",
  mindmap: "思维导图",
  timeline: "时间线",
};

export function ArtifactSources({
  sources,
  onSource,
}: {
  sources: Source[];
  onSource: (source: Source) => void;
}) {
  return sources.length ? (
    <ul className="mt-2 space-y-1">
      {sources.map((source, index) => (
        <li key={`${source.chunk_id}-${index}`}>
          <Button
            variant="link"
            size="sm"
            className="h-auto whitespace-normal px-0 text-left"
            onClick={() => onSource(source)}
          >
            {source.locations.length
              ? source.locations.map(formatKnowledgeLocation).join(" · ")
              : "打开对应原件"}
            {source.quote ? ` · ${safeKnowledgeText(source.quote)}` : ""}
          </Button>
        </li>
      ))}
    </ul>
  ) : null;
}

export function KnowledgeArtifacts({
  client,
  baseId,
  onSource,
}: {
  client: KnowledgeClient;
  baseId: string;
  onSource: (source: Source) => void;
}) {
  const [kind, setKind] = useState<Kind>("wiki");
  const [page, setPage] = useState<KnowledgeSchema<"LibraryArtifactPage">>();
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [artifact, setArtifact] =
    useState<KnowledgeSchema<"LibraryArtifactDetail">>();
  const [history, setHistory] =
    useState<KnowledgeSchema<"LibraryArtifactPage">>();
  const [change, setChange] =
    useState<KnowledgeSchema<"LibraryArtifactDiff">>();
  const [edit, setEdit] = useState<{ markdown: string; note: string }>();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    void client
      .browseArtifacts(
        baseId,
        new URLSearchParams({ kind, offset: String(offset) }),
        controller.signal,
      )
      .then((value) => {
        if (!controller.signal.aborted) setPage(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("编译产物列表读取失败。");
      });
    return () => controller.abort();
  }, [baseId, client, kind, offset, revision]);
  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    void client
      .getArtifact(baseId, selected, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setArtifact(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("产物版本读取失败。");
      });
    return () => controller.abort();
  }, [baseId, client, selected]);

  function open(version: string) {
    setEdit(undefined);
    setChange(undefined);
    setArtifact(undefined);
    setError("");
    if (version !== selected) setSelected(version);
    else if (artifact) setArtifact(artifact);
  }

  async function loadHistory(
    item: KnowledgeSchema<"LibraryArtifactDetail">,
    offset = 0,
  ) {
    try {
      const next = await client.browseArtifacts(
        baseId,
        new URLSearchParams({ key: item.version.key, offset: String(offset) }),
      );
      setHistory((current) =>
        offset && current
          ? { ...next, items: [...current.items, ...next.items] }
          : next,
      );
    } catch {
      setError("版本历史读取失败。");
    }
  }

  async function openRelated(slug: string) {
    try {
      const result = await client.browseArtifacts(
        baseId,
        new URLSearchParams({ kind: "wiki", slug, limit: "1" }),
      );
      if (!result.items.length) {
        setError("这篇关联页面当前没有发布版本。");
        return;
      }
      setHistory(undefined);
      open(result.items[0].versionId);
    } catch {
      setError("关联页面读取失败。");
    }
  }

  async function publish() {
    if (!artifact || !edit?.markdown.trim() || !edit.note.trim()) return;
    setSaving(true);
    setError("");
    try {
      const next = await client.publishWiki(
        baseId,
        artifact.version.versionId,
        edit,
      );
      setEdit(undefined);
      setHistory(undefined);
      setSelected(next.version.versionId);
      setArtifact(next);
      setRevision((value) => value + 1);
    } catch {
      setError("Wiki 发布失败。请确认当前版本后重新提交。");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid min-h-0 flex-1 gap-4 overflow-auto lg:grid-cols-[minmax(14rem,0.7fr)_minmax(0,1.5fr)]">
      <aside className="rounded-lg border p-4">
        <label className="grid gap-2">
          产物类型
          <select
            className="rounded-md border bg-background p-2"
            value={kind}
            onChange={(event) => {
              setKind(event.target.value as Kind);
              setSelected(undefined);
              setArtifact(undefined);
              setHistory(undefined);
              setChange(undefined);
              setEdit(undefined);
              setOffset(0);
              setError("");
            }}
          >
            {Object.entries(labels).map(([key, title]) => (
              <option key={key} value={key}>
                {title}
              </option>
            ))}
          </select>
        </label>
        {page?.pending ? (
          <p role="status" className="mt-2 text-sm">
            后台正在更新库级产物。
          </p>
        ) : null}
        <ul className="mt-2">
          {page?.items.map((item) => (
            <li key={item.versionId}>
              <Button
                variant={selected === item.versionId ? "secondary" : "ghost"}
                className="h-auto w-full justify-start whitespace-normal py-2 text-left"
                onClick={() => {
                  setHistory(undefined);
                  open(item.versionId);
                }}
              >
                {safeKnowledgeText(item.title)}
              </Button>
            </li>
          ))}
        </ul>
        {page && !page.items.length ? (
          <p className="mt-3 text-sm text-muted-foreground">
            当前没有已发布的产物。
          </p>
        ) : null}
        <div className="mt-3 flex gap-2">
          {offset ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => setOffset(Math.max(0, offset - 30))}
            >
              上一页
            </Button>
          ) : null}
          {page?.nextOffset != null ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => setOffset(page.nextOffset!)}
            >
              下一页
            </Button>
          ) : null}
        </div>
      </aside>
      <article className="min-w-0 space-y-3 rounded-lg border p-4">
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}
        {selected && !artifact && !error ? (
          <ArtifactSkeleton label="正在读取产物" />
        ) : null}
        {artifact ? (
          <>
            <h2 className="[font:var(--ds-font-heading-medium)]">
              {safeKnowledgeText(artifact.version.title)}
            </h2>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => void loadHistory(artifact)}
              >
                版本历史
              </Button>
              {artifact.version.kind === "wiki" &&
              artifact.version.active &&
              !edit ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setEdit({ markdown: artifact.markdown, note: "" })
                  }
                >
                  编辑 Wiki
                </Button>
              ) : null}
            </div>
            {edit ? (
              <form
                className="grid gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  void publish();
                }}
              >
                <textarea
                  aria-label="Wiki 正文"
                  className="min-h-52 rounded-md border bg-background p-2"
                  required
                  value={edit.markdown}
                  onChange={(event) =>
                    setEdit({ ...edit, markdown: event.target.value })
                  }
                />
                <Input
                  aria-label="发布说明"
                  placeholder="发布说明"
                  required
                  maxLength={1000}
                  value={edit.note}
                  onChange={(event) =>
                    setEdit({ ...edit, note: event.target.value })
                  }
                />
                <div className="flex gap-2">
                  <Button type="submit" disabled={saving}>
                    发布 Wiki
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={saving}
                    onClick={() => setEdit(undefined)}
                  >
                    取消
                  </Button>
                </div>
              </form>
            ) : (
              <div className="break-words">
                <Markdown
                  remarkPlugins={[remarkGfm]}
                  skipHtml
                  disallowedElements={["img", "a"]}
                  unwrapDisallowed
                >
                  {safeKnowledgeText(artifact.markdown)}
                </Markdown>
              </div>
            )}
            {artifact.content.related_slugs?.length ? (
              <div className="flex flex-wrap items-center gap-1">
                关联页面
                {artifact.content.related_slugs.map((slug) => (
                  <Button
                    size="sm"
                    variant="link"
                    key={slug}
                    onClick={() => void openRelated(slug)}
                  >
                    {slug}
                  </Button>
                ))}
              </div>
            ) : null}
            {artifact.content.sections.map((section, index) => (
              <ArtifactSources
                key={index}
                sources={section.sources}
                onSource={onSource}
              />
            ))}
            {history ? (
              <section className="border-t pt-3" aria-label="版本历史">
                {history.items.map((item) => (
                  <div
                    className="flex flex-wrap items-center gap-2"
                    key={item.versionId}
                  >
                    <Button
                      size="sm"
                      variant="link"
                      onClick={() => open(item.versionId)}
                    >
                      {new Date(item.publishedAt).toLocaleString()} ·{" "}
                      {item.origin === "manual" ? "手动发布" : "自动发布"}
                    </Button>
                    {item.note ? (
                      <span className="text-sm">
                        {safeKnowledgeText(item.note)}
                      </span>
                    ) : null}
                    {item.versionId !== artifact.version.versionId ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          void client
                            .compareArtifacts(
                              baseId,
                              item.versionId,
                              artifact.version.versionId,
                            )
                            .then(setChange)
                            .catch(() => setError("版本差异读取失败。"))
                        }
                      >
                        与当前预览版本对比
                      </Button>
                    ) : null}
                  </div>
                ))}
                {history.nextOffset != null ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      void loadHistory(artifact, history.nextOffset!)
                    }
                  >
                    更多版本
                  </Button>
                ) : null}
              </section>
            ) : null}
            {change ? (
              <pre
                className="overflow-auto rounded-md border p-3 text-sm"
                aria-label="版本差异"
              >
                {safeKnowledgeText(change.lines.join("\n"))}
              </pre>
            ) : null}
          </>
        ) : null}
      </article>
    </div>
  );
}
