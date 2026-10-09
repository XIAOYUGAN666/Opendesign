"use client";

import { useMemo } from "react";
import {
  useAuiState,
  type TextMessagePartComponent,
} from "@assistant-ui/react";

import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import { KnowledgeCitationTextNodes } from "@/components/chat/knowledge-citation-text";
import {
  parseKnowledgeCitations,
  parseKnowledgeTaskArgs,
  knowledgeAnswerGate,
} from "@/lib/agent-server/knowledge-research-contract";

/** Settled final text links only citations validated in this AI message. */
export const KnowledgeCitationTextPart: TextMessagePartComponent = (part) => {
  const parts = useAuiState((state) => state.message.parts);
  const citationPart = parts.find(
    (p) => p.type === "data" && p.name === "knowledge_citations",
  );
  const parsed =
    citationPart?.type === "data"
      ? parseKnowledgeCitations(citationPart.data)
      : null;
  const tasks = parts.filter(
    (p): p is Extract<typeof p, { type: "tool-call" }> =>
      p.type === "tool-call" &&
      p.toolName === "task" &&
      parseKnowledgeTaskArgs(p.args) !== null,
  );
  const data = tasks.some((task) => task.toolCallId === parsed?.taskToolCallId)
    ? parsed
    : null;
  const answerGate =
    tasks.length === 0
      ? null
      : tasks.length !== 1
        ? "failed"
        : knowledgeAnswerGate(tasks[0].toolCallId, tasks[0].result, data);
  const messageId = useAuiState((state) => state.message.id);
  const components = useMemo(() => {
    if (!data) return undefined;
    return {
      p: ({ children, ...props }: React.ComponentProps<"p">) => (
        <p
          className="aui-md-p my-3 min-w-0 break-words leading-relaxed first:mt-0 last:mb-0"
          {...props}
        >
          <KnowledgeCitationTextNodes messageId={messageId} data={data}>
            {children}
          </KnowledgeCitationTextNodes>
        </p>
      ),
      li: ({ children, ...props }: React.ComponentProps<"li">) => (
        <li {...props}>
          <KnowledgeCitationTextNodes messageId={messageId} data={data}>
            {children}
          </KnowledgeCitationTextNodes>
        </li>
      ),
    };
  }, [data, messageId]);
  if (answerGate !== null && answerGate !== "grounded") {
    const safe =
      answerGate === "failed" ||
      (answerGate === "pending" && part.status.type !== "running")
        ? "无法验证知识库引用，暂不提供结论。"
        : answerGate === "no_evidence"
          ? "知识库中未找到可引用的证据，无法给出可靠结论。"
          : answerGate === "stopped"
            ? "知识库研究已停止，暂不提供结论。"
            : "正在验证知识库引用，暂不展示结论。";
    return (
      <p aria-live="polite" className="min-w-0 break-words">
        {safe}
      </p>
    );
  }
  return <MarkdownText components={components} />;
};
