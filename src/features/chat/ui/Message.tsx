import {
  AttachmentPrimitive,
  ErrorPrimitive,
  groupPartByType,
  MessagePrimitive,
} from "@assistant-ui/react";

import { DataParts } from "../assistant-ui/DataParts";
import { MarkdownText } from "../assistant-ui/MarkdownText";
import { MessageActions } from "../assistant-ui/MessageActions";
import {
  Reasoning,
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
} from "../assistant-ui/Reasoning";
import { ToolFallback } from "../assistant-ui/ToolFallback";
import { ToolGroupContent, ToolGroupRoot, ToolGroupTrigger } from "../assistant-ui/ToolGroup";

export function Message() {
  return (
    <MessagePrimitive.Root className="opendesign-message">
      <div className="opendesign-message__attachments">
        <MessagePrimitive.Attachments>
          {() => (
            <AttachmentPrimitive.Root className="opendesign-attachment-chip">
              <span className="opendesign-attachment-chip__name">
                <AttachmentPrimitive.Name />
              </span>
            </AttachmentPrimitive.Root>
          )}
        </MessagePrimitive.Attachments>
      </div>
      <div className="opendesign-message__body">
        <MessagePrimitive.GroupedParts
          groupBy={groupPartByType({
            reasoning: ["group-chain-of-thought", "group-reasoning"],
            "tool-call": ["group-chain-of-thought", "group-tool"],
            "standalone-tool-call": [],
          })}
        >
          {({ part, children }) => {
            switch (part.type) {
              case "group-chain-of-thought":
                return <div className="opendesign-chain-of-thought">{children}</div>;
              case "group-reasoning": {
                const running = part.status.type === "running";
                return (
                  <ReasoningRoot active={running} defaultOpen={running}>
                    <ReasoningTrigger active={running} />
                    <ReasoningContent aria-busy={running}>
                      <ReasoningText>{children}</ReasoningText>
                    </ReasoningContent>
                  </ReasoningRoot>
                );
              }
              case "group-tool":
                return (
                  <ToolGroupRoot defaultOpen={part.status.type === "running"}>
                    <ToolGroupTrigger
                      active={part.status.type === "running"}
                      count={part.indices.length}
                    />
                    <ToolGroupContent>{children}</ToolGroupContent>
                  </ToolGroupRoot>
                );
              case "text":
                return <MarkdownText />;
              case "reasoning":
                return <Reasoning {...part} />;
              case "tool-call":
                return part.toolUI ?? <ToolFallback {...part} />;
              case "data":
                return part.dataRendererUI ?? <DataParts {...part} />;
              case "indicator":
                return <span className="opendesign-message__indicator" aria-label="助手正在生成" />;
              default:
                return null;
            }
          }}
        </MessagePrimitive.GroupedParts>
        <MessagePrimitive.Error>
          <ErrorPrimitive.Root className="opendesign-message-error" role="alert">
            <ErrorPrimitive.Message />
          </ErrorPrimitive.Root>
        </MessagePrimitive.Error>
      </div>
      <MessageActions />
    </MessagePrimitive.Root>
  );
}
