"use client";

import {
  Children,
  cloneElement,
  createContext,
  isValidElement,
  useContext,
  type ReactNode,
} from "react";
import {
  makeAssistantDataUI,
  useAuiState,
  type DataMessagePartComponent,
} from "@assistant-ui/react";

import {
  parseKnowledgeCitations,
  type KnowledgeAnswerGate,
  type KnowledgeCitationsV1,
} from "@/lib/agent-server/knowledge-research-contract";

export function knowledgeCitationDomId(
  messageId: string,
  taskToolCallId: string,
  evidenceId: string,
): string {
  return `knowledge-citation-${encodeURIComponent(messageId)}-${encodeURIComponent(taskToolCallId)}-${evidenceId}`;
}

export const KnowledgeCitationContext =
  createContext<KnowledgeCitationsV1 | null>(null);

export const KnowledgeAnswerGateContext =
  createContext<KnowledgeAnswerGate | null>(null);

export function useKnowledgeAnswerGate(): KnowledgeAnswerGate | null {
  return useContext(KnowledgeAnswerGateContext);
}

export function useKnowledgeCitations(): KnowledgeCitationsV1 | null {
  return useContext(KnowledgeCitationContext);
}

function linkedNodes(
  node: ReactNode,
  messageId: string,
  data: KnowledgeCitationsV1,
): ReactNode {
  if (typeof node === "string") {
    const byId = new Map(
      data.citations.map((citation) => [citation.evidenceId, citation]),
    );
    return node.split(/(\[E[1-9][0-9]*\])/g).map((segment, index) => {
      const id = segment.startsWith("[") ? segment.slice(1, -1) : "";
      const citation = byId.get(id);
      if (!citation) return segment;
      return (
        <button
          key={`${index}-${id}`}
          type="button"
          aria-label={`查看引用 ${id} · ${citation.documentName}`}
          className="text-primary focus-visible:ring-ring rounded-sm underline underline-offset-2 focus-visible:ring-2"
          onClick={() => {
            const target = document.getElementById(
              knowledgeCitationDomId(messageId, data.taskToolCallId, id),
            );
            target?.scrollIntoView({ block: "nearest", behavior: "auto" });
            target?.focus();
          }}
        >
          {segment}
        </button>
      );
    });
  }
  if (isValidElement<{ children?: ReactNode }>(node)) {
    if (node.type === "code" || node.type === "pre" || node.type === "a")
      return node;
    return cloneElement(node, {
      children: Children.map(node.props.children, (child) =>
        linkedNodes(child, messageId, data),
      ),
    });
  }
  if (Array.isArray(node))
    return node.map((child) => linkedNodes(child, messageId, data));
  return node;
}

export function KnowledgeCitationTextNodes({
  messageId,
  data,
  children,
}: Readonly<{
  messageId: string;
  data: KnowledgeCitationsV1;
  children: ReactNode;
}>) {
  return <>{linkedNodes(children, messageId, data)}</>;
}

export function KnowledgeCitationCards({
  messageId,
  data,
}: Readonly<{ messageId: string; data: KnowledgeCitationsV1 }>) {
  if (data.citations.length === 0) return null;
  return (
    <section
      aria-label="知识库引用证据"
      data-knowledge-snapshot={data.snapshotId}
      className="mt-3 space-y-2"
    >
      {data.citations.map((citation) => {
        const id = knowledgeCitationDomId(
          messageId,
          data.taskToolCallId,
          citation.evidenceId,
        );
        const page = citation.pageRange
          ? citation.pageRange[0] === citation.pageRange[1]
            ? `第 ${citation.pageRange[0] + 1} 页`
            : `第 ${citation.pageRange[0] + 1} 至 ${citation.pageRange[1] + 1} 页`
          : citation.pageIndex === null
            ? "页码未提供"
            : `第 ${citation.pageIndex + 1} 页`;
        return (
          <article
            key={id}
            id={id}
            aria-label={`${citation.evidenceId} · ${citation.documentName}`}
            tabIndex={-1}
            className="border-border bg-card scroll-mt-8 min-w-0 rounded-lg border px-3 py-2 outline-none focus-visible:ring-2"
          >
            <p className="min-w-0 break-words text-sm font-medium">
              {citation.evidenceId} · {citation.knowledgeBaseName} ·{" "}
              {citation.documentName}
            </p>
            <p className="text-muted-foreground mt-1 min-w-0 break-words text-xs">
              {page} · {citation.pointKind} ·{" "}
              {citation.retrievalBranches.join(", ")}
            </p>
            <p className="mt-2 min-w-0 whitespace-pre-wrap break-words text-sm">
              {citation.excerpt}
            </p>
          </article>
        );
      })}
    </section>
  );
}

export const KnowledgeCitationsDataPart: DataMessagePartComponent = ({
  data,
}) => {
  const messageId = useAuiState((state) => state.message.id);
  const parsed = parseKnowledgeCitations(data);
  if (!parsed) return null;
  return <KnowledgeCitationCards messageId={messageId} data={parsed} />;
};

/** Global data renderer for the fallback message path; it is not an LLM tool. */
export const KnowledgeCitationsDataUI = makeAssistantDataUI({
  name: "knowledge_citations",
  render: KnowledgeCitationsDataPart,
});
