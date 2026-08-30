import {
  ActionBarPrimitive,
  AuiIf,
  ErrorPrimitive,
  MessagePrimitive,
  type EnrichedPartState,
} from "@assistant-ui/react";
import { Check, Copy } from "lucide-react";

import { AssistantTextPart } from "@/features/conversation/ui/assistant-text-part";
import { Button } from "@/components/ui/button";

function UnsupportedMessagePart({ type }: { readonly type: string }) {
  return (
    <div
      role="alert"
      className="border-warning/30 bg-warning/10 text-content-muted rounded-md border px-3 py-2 text-sm"
    >
      暂不支持此消息内容
      <span className="sr-only">类型：{type}</span>
    </div>
  );
}

function renderPart(part: EnrichedPartState) {
  if (part.type === "text") return <AssistantTextPart {...part} />;
  return <UnsupportedMessagePart type={part.type} />;
}

function SafeMessageError() {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root
        role="alert"
        className="border-destructive/30 bg-destructive/10 text-destructive mt-2 rounded-md border px-3 py-2 text-sm"
      >
        消息发送失败，请重试。
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
}

function CopyAnswerAction() {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      className="text-content-muted flex items-center"
    >
      <ActionBarPrimitive.Copy
        render={
          <Button
            aria-label="复制回答"
            className="size-8"
            size="icon"
            type="button"
            variant="ghost"
          />
        }
      >
        <AuiIf condition={(s) => s.message.isCopied}>
          <Check aria-hidden="true" className="size-4" />
        </AuiIf>
        <AuiIf condition={(s) => !s.message.isCopied}>
          <Copy aria-hidden="true" className="size-4" />
        </AuiIf>
      </ActionBarPrimitive.Copy>
    </ActionBarPrimitive.Root>
  );
}

export function ConversationMessage() {
  return (
    <MessagePrimitive.Root
      className="px-2 py-1"
      data-slot="conversation-message"
    >
      <MessagePrimitive.If user>
        <div className="ml-auto max-w-[85%] rounded-2xl bg-surface-subtle px-4 py-2 text-sm leading-6 wrap-break-word">
          <MessagePrimitive.Parts>
            {({ part }) => renderPart(part)}
          </MessagePrimitive.Parts>
        </div>
      </MessagePrimitive.If>
      <MessagePrimitive.If assistant>
        <div className="max-w-none text-sm leading-6 wrap-break-word">
          <MessagePrimitive.Parts>
            {({ part }) => renderPart(part)}
          </MessagePrimitive.Parts>
          <SafeMessageError />
          <CopyAnswerAction />
        </div>
      </MessagePrimitive.If>
    </MessagePrimitive.Root>
  );
}
