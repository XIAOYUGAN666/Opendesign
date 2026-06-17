import { ArrowUp, Paperclip, Square } from "lucide-react";
import { ComposerPrimitive } from "@assistant-ui/react";

import { McpConfig } from "../assistant-ui/McpConfig";

type ComposerProps = {
  threadId: string;
};

export function Composer({ threadId }: ComposerProps) {
  return (
    <ComposerPrimitive.Root aria-label="消息输入区">
      <ComposerPrimitive.Input
        aria-label="发送消息"
        className="opendesign-composer__input"
        placeholder="发个消息......（@ 提及，/ 用于命令）"
      />
      <div className="opendesign-composer__toolbar">
        <ComposerPrimitive.AddAttachment aria-label="添加附件" className="chat-icon-button">
          <Paperclip aria-hidden="true" size={16} />
        </ComposerPrimitive.AddAttachment>
        <McpConfig threadId={threadId} />
        <div aria-label="附件列表">
          <ComposerPrimitive.Attachments>
            {({ attachment }) => <span>{attachment.name}</span>}
          </ComposerPrimitive.Attachments>
        </div>
        <ComposerPrimitive.Cancel aria-label="停止生成" className="chat-icon-button">
          <Square aria-hidden="true" size={16} />
        </ComposerPrimitive.Cancel>
        <ComposerPrimitive.Send aria-label="发送消息" className="chat-icon-button">
          <ArrowUp aria-hidden="true" size={16} />
        </ComposerPrimitive.Send>
      </div>
    </ComposerPrimitive.Root>
  );
}
