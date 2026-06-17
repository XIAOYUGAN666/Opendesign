import { ArrowUp, Paperclip, Square } from "lucide-react";
import { ComposerPrimitive } from "@assistant-ui/react";

import { McpConfig } from "../assistant-ui/McpConfig";

type ComposerProps = {
  threadId: string;
};

export function Composer({ threadId }: ComposerProps) {
  return (
    <ComposerPrimitive.Root>
      <ComposerPrimitive.Input placeholder="发个消息......（@ to ment，/ 用于命令）" />
      <div className="opendesign-composer__toolbar">
        <ComposerPrimitive.AddAttachment>
          <Paperclip aria-hidden="true" size={16} />
        </ComposerPrimitive.AddAttachment>
        <McpConfig threadId={threadId} />
        <div aria-label="附件列表">
          <ComposerPrimitive.Attachments>
            {({ attachment }) => <span>{attachment.name}</span>}
          </ComposerPrimitive.Attachments>
        </div>
        <ComposerPrimitive.Cancel>
          <Square aria-hidden="true" size={16} />
        </ComposerPrimitive.Cancel>
        <ComposerPrimitive.Send>
          <ArrowUp aria-hidden="true" size={16} />
        </ComposerPrimitive.Send>
      </div>
    </ComposerPrimitive.Root>
  );
}
