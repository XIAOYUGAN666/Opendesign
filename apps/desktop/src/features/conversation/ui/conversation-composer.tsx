import { AuiIf, ComposerPrimitive } from "@assistant-ui/react";
import { ArrowUp, Square } from "lucide-react";

import { Button } from "@/components/ui/button";

export type ConversationComposerProps = {
  readonly autoFocus?: boolean;
};

export function ConversationComposer({
  autoFocus = false,
}: ConversationComposerProps) {
  return (
    <ComposerPrimitive.Root
      aria-label="发送消息"
      className="border-border-default bg-surface-panel focus-within:border-focus-ring flex w-full items-end gap-2 rounded-2xl border p-2 shadow-sm"
    >
      <ComposerPrimitive.Input
        aria-label="发送消息"
        autoFocus={autoFocus}
        className="max-h-48 min-h-10 min-w-0 flex-1 resize-none bg-transparent px-2 py-1 text-sm leading-6 outline-none"
        enterKeyHint="send"
        placeholder="输入消息"
        rows={1}
      />
      <AuiIf condition={(state) => !state.thread.isRunning}>
        <ComposerPrimitive.Send
          render={<Button aria-label="发送" size="icon" type="submit" />}
        >
          <ArrowUp aria-hidden="true" className="size-4" />
        </ComposerPrimitive.Send>
      </AuiIf>
      <AuiIf condition={(state) => state.thread.isRunning}>
        <ComposerPrimitive.Cancel
          render={<Button aria-label="停止生成" size="icon" type="button" />}
        >
          <Square aria-hidden="true" className="size-3.5 fill-current" />
        </ComposerPrimitive.Cancel>
      </AuiIf>
    </ComposerPrimitive.Root>
  );
}
