"use client";

import {
  Children,
  cloneElement,
  isValidElement,
  useMemo,
  type ReactNode,
} from "react";
import {
  getExternalStoreMessages,
  makeAssistantDataUI,
  useAuiState,
  type DataMessagePartProps,
  type TextMessagePartProps,
  type ThreadMessage,
} from "@assistant-ui/react";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import {
  parseSourcePresentation,
  readLegacySourceDisplay,
  type SourcePresentation,
  type LegacySourceDisplay,
} from "@/lib/agent-server/source-contract";

function sourceIds(
  input: ThreadMessage | ThreadMessage["content"][number],
): string[] {
  // The public helper caches its result. Store snapshots are immutable;
  // retain their original symbol bindings on a writable shallow copy.
  return getExternalStoreMessages<unknown>({ ...input }).flatMap((raw) => {
    if (!raw || typeof raw !== "object") return [];
    const item = raw as { id?: unknown; role?: unknown; type?: unknown };
    return typeof item.id === "string" &&
      (item.role === "assistant" || item.type === "ai")
      ? [item.id]
      : [];
  });
}

function currentSources(
  message: Pick<ThreadMessage, "id" | "content">,
  ids: readonly string[],
) {
  const scope = ids.length ? ids : [message.id];
  const latest = new Map<string, SourcePresentation>();
  for (const part of message.content) {
    if (part.type !== "data" || part.name !== "sources") continue;
    const parsed = parseSourcePresentation(part.data);
    if (parsed && scope.includes(parsed.sourceMessageId))
      latest.set(parsed.sourceMessageId, parsed);
  }
  return latest;
}

type DisplaySource = {
  key: string;
  domId: string;
  documentName: string;
  knowledgeBaseName: string;
  excerpt: string;
  pageIndex?: number | null;
  pageRange?: readonly unknown[] | null;
};
function displaySources(
  data: SourcePresentation | LegacySourceDisplay,
): DisplaySource[] {
  if ("sources" in data) {
    return [
      ...new Map(data.sources.map((item) => [item.sourceId, item])).values(),
    ].map((item) => ({
      ...item,
      key: item.sourceId,
      domId: `source-${encodeURIComponent(data.sourceMessageId)}-${encodeURIComponent(item.sourceId)}`,
    }));
  }
  return data.citations.map((item) => ({
    ...item,
    key: item.evidenceId,
    domId: `source-${encodeURIComponent(data.sourceMessageId)}-${encodeURIComponent(data.taskToolCallId)}-${item.evidenceId}`,
  }));
}
function pageLabel(item: DisplaySource) {
  if (item.pageRange) {
    const [start, end] = item.pageRange as readonly number[];
    return start === end
      ? `第 ${start + 1} 页`
      : `第 ${start + 1} 至 ${end + 1} 页`;
  }
  return item.pageIndex == null ? "页码未提供" : `第 ${item.pageIndex + 1} 页`;
}
function htmlProps<T extends { node?: unknown }>(props: T): Omit<T, "node"> {
  const attributes = { ...props };
  delete attributes.node;
  return attributes;
}
function linkedNodes(
  node: ReactNode,
  sources: ReadonlyMap<string, DisplaySource>,
): ReactNode {
  if (typeof node === "string") {
    return node
      .split(/(\[(?:[0-9a-f]{64}:[A-Za-z0-9_-]+|E[1-9][0-9]*)\])/g)
      .map((segment, index) => {
        const key = segment.slice(1, -1);
        const source = sources.get(key);
        if (!source || segment !== `[${key}]`) return segment;
        return (
          <button
            key={`${index}-${key}`}
            type="button"
            className="text-primary focus-visible:ring-ring rounded-sm underline underline-offset-2 focus-visible:ring-2"
            aria-label={`查看来源 · ${source.documentName}`}
            onClick={() => {
              const card = document.getElementById(source.domId);
              card?.scrollIntoView?.({ block: "nearest" });
              card?.focus();
            }}
          >
            {segment}
          </button>
        );
      });
  }
  if (
    isValidElement<{ children?: ReactNode; node?: { tagName?: string } }>(node)
  ) {
    const tag =
      typeof node.type === "string" ? node.type : node.props.node?.tagName;
    if (tag && ["code", "pre", "a"].includes(tag)) return node;
    return cloneElement(node, {
      children: Children.map(node.props.children, (child) =>
        linkedNodes(child, sources),
      ),
    });
  }
  if (Array.isArray(node))
    return node.map((child) => linkedNodes(child, sources));
  return node;
}
function SourceCards({
  data,
}: {
  data: SourcePresentation | LegacySourceDisplay;
}) {
  const sources = displaySources(data);
  if (!sources.length) return null;
  return (
    <section aria-label="来源" className="mt-3 space-y-2">
      {sources.map((item) => (
        <article
          key={item.domId}
          id={item.domId}
          aria-label={item.documentName}
          tabIndex={-1}
          className="border-border bg-card scroll-mt-8 min-w-0 rounded-lg border px-3 py-2 outline-none focus-visible:ring-2"
        >
          <p className="min-w-0 break-words text-sm font-medium">
            {item.knowledgeBaseName} · {item.documentName}
          </p>
          <p className="text-muted-foreground mt-1 text-xs">
            {pageLabel(item)}
          </p>
          <p className="mt-2 min-w-0 whitespace-pre-wrap break-words text-sm">
            {item.excerpt}
          </p>
        </article>
      ))}
    </section>
  );
}
function SourceDataPart({ data }: DataMessagePartProps) {
  const message = useAuiState((state) => state.message);
  const parsed = parseSourcePresentation(data);
  if (
    !parsed ||
    currentSources(message, sourceIds(message)).get(parsed.sourceMessageId) !==
      data
  )
    return null;
  return <SourceCards data={parsed} />;
}
function LegacySourceDataPart({ data }: DataMessagePartProps) {
  const message = useAuiState((state) => state.message);
  const parsed = readLegacySourceDisplay(data, {
    historyReadOnly: true,
    sourceMessageId: message.id,
  });
  const latest = message.content
    .filter(
      (part) => part.type === "data" && part.name === "knowledge_citations",
    )
    .at(-1);
  if (!parsed || latest?.type !== "data" || latest.data !== data) return null;
  return <SourceCards data={parsed} />;
}
const CurrentSourcesUI = makeAssistantDataUI({
  name: "sources",
  render: SourceDataPart,
});
const LegacySourcesUI = makeAssistantDataUI({
  name: "knowledge_citations",
  render: LegacySourceDataPart,
});
export function SourceDataUI({
  historyReadOnly = false,
}: {
  historyReadOnly?: boolean;
}) {
  return (
    <>
      <CurrentSourcesUI />
      {historyReadOnly && <LegacySourcesUI />}
    </>
  );
}

/** Optional content enhancement; it never decides task or answer validity. */
export function SourceTextPart({
  historyReadOnly = false,
}: TextMessagePartProps & { historyReadOnly?: boolean }) {
  const message = useAuiState((state) => state.message);
  const part = useAuiState((state) => state.part);
  const messageIds = sourceIds(message).join("\n");
  const partIds = sourceIds(part).join("\n");
  const { content, id } = message;
  const components = useMemo(() => {
    const ids = partIds ? partIds.split("\n") : [];
    const current = [
      ...currentSources(
        { content, id },
        messageIds ? messageIds.split("\n") : [],
      ).values(),
    ].filter((data) => !ids.length || ids.includes(data.sourceMessageId));
    const displayed = current.flatMap(displaySources);
    if (historyReadOnly) {
      const legacy = content
        .filter(
          (item) => item.type === "data" && item.name === "knowledge_citations",
        )
        .at(-1);
      const data =
        legacy?.type === "data"
          ? readLegacySourceDisplay(legacy.data, {
              historyReadOnly,
              sourceMessageId: id,
            })
          : undefined;
      if (data) displayed.push(...displaySources(data));
    }
    if (!displayed.length) return undefined;
    const sources = new Map(displayed.map((item) => [item.key, item]));
    return {
      p: ({
        children,
        ...props
      }: React.ComponentProps<"p"> & { node?: unknown }) => (
        <p
          className="aui-md-p my-3 min-w-0 break-words leading-relaxed first:mt-0 last:mb-0"
          {...htmlProps(props)}
        >
          {linkedNodes(children, sources)}
        </p>
      ),
      li: ({
        children,
        ...props
      }: React.ComponentProps<"li"> & { node?: unknown }) => (
        <li {...htmlProps(props)}>{linkedNodes(children, sources)}</li>
      ),
    };
    // Hover/copy changes must not replace Markdown component types mid-click.
    // Only content, source scope and the local read-only option affect links.
  }, [content, id, messageIds, partIds, historyReadOnly]);
  return <MarkdownText components={components} />;
}
