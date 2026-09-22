"use client";

import {
  MessagePrimitive,
  useAuiState,
} from "@assistant-ui/react";
import { useLangChainInterrupts } from "@assistant-ui/react-langchain";

import { AssistantMessageShell } from "@/components/assistant-ui/elements/thread.aui";
import { File } from "@/components/assistant-ui/elements/file";
import { Image } from "@/components/assistant-ui/elements/image";
import { SessionTimeline } from "@/components/assistant-ui/session-timeline";
import { KnowledgeCitationTextPart } from "@/components/chat/knowledge-citation-text-part";
import {
  KnowledgeAnswerGateContext,
  KnowledgeCitationContext,
} from "@/components/chat/knowledge-citation-text";
import {
  parseKnowledgeCitations,
  parseKnowledgeTaskArgs,
  knowledgeAnswerGate,
} from "@/lib/agent-server/knowledge-research-contract";
import { parseApprovalInterrupt } from "@/lib/agent-server/approval-contract";

export function AssistantMessage() {
  const messageParts = useAuiState((state) => state.message.parts);
  const citationParts = messageParts.filter(
    (part): part is Extract<typeof part, { type: "data" }> =>
      part.type === "data" &&
      typeof (part as { name?: string }).name === "string" &&
      (part as { name: string }).name === "knowledge_citations",
  );
  const parsed =
    citationParts.length > 0
      ? parseKnowledgeCitations(citationParts[0].data)
      : null;
  const hasTask = messageParts.some(
    (part) =>
      part.type === "tool-call" &&
      part.toolCallId === parsed?.taskToolCallId &&
      part.toolName === "task" &&
      parseKnowledgeTaskArgs(part.args) !== null,
  );
  const citations = hasTask ? parsed : null;
  const knowledgeTasks = messageParts.filter(
    (part): part is Extract<typeof part, { type: "tool-call" }> =>
      part.type === "tool-call" &&
      part.toolName === "task" &&
      parseKnowledgeTaskArgs(part.args) !== null,
  );
  const answerGate =
    knowledgeTasks.length === 0
      ? null
      : knowledgeTasks.length !== 1
        ? "failed"
        : knowledgeAnswerGate(
            knowledgeTasks[0].toolCallId,
            knowledgeTasks[0].result,
            citations,
          );

  const interrupts = useLangChainInterrupts();
  const hasMatchingApproval = interrupts.some((item) => {
    const parsedApproval = parseApprovalInterrupt(item);
    return (
      parsedApproval.status === "valid" &&
      parsedApproval.interrupt.payload.actions.some((action) =>
        messageParts.some(
          (part) =>
            part.type === "tool-call" &&
            part.toolCallId === action.tool_call_id,
        ),
      )
    );
  });

  const lastTextIndex = messageParts.reduce(
    (last, part, index) => (part.type === "text" ? index : last),
    -1,
  );
  const hasProcess = messageParts.some(
    (part, index) =>
      part.type === "reasoning" ||
      part.type === "tool-call" ||
      (part.type === "text" && index !== lastTextIndex),
  );

  return (
    <KnowledgeAnswerGateContext.Provider value={answerGate}>
      <KnowledgeCitationContext.Provider value={citations}>
        <AssistantMessageShell>
          <SessionTimeline />
          <MessagePrimitive.Parts>
            {({ part }) => {
              switch (part.type) {
                case "text":
                  if (hasProcess && part !== messageParts[lastTextIndex]) {
                    return null;
                  }
                  return <KnowledgeCitationTextPart {...part} />;
                case "data":
                  return part.dataRendererUI;
                case "file":
                  return (
                    <div
                      data-slot="aui_assistant-message-file"
                      className="py-1"
                    >
                      <File {...part} />
                    </div>
                  );
                case "image":
                  return (
                    <div
                      data-slot="aui_assistant-message-image"
                      className="py-1"
                    >
                      <Image {...part} />
                    </div>
                  );
                default:
                  return null;
              }
            }}
          </MessagePrimitive.Parts>
        </AssistantMessageShell>
      </KnowledgeCitationContext.Provider>
    </KnowledgeAnswerGateContext.Provider>
  );
}
