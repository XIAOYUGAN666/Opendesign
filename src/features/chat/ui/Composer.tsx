import { ArrowUp, Mic, Plus, Square } from "lucide-react";
import { AttachmentPrimitive, AuiIf, ComposerPrimitive } from "@assistant-ui/react";

import { McpConfig } from "../assistant-ui/McpConfig";
import { ModelSelector } from "../features/model-selector/ModelSelector";

type ComposerProps = {
  threadId: string;
};

export function Composer({ threadId }: ComposerProps) {
  return (
    <ComposerPrimitive.Root className="opendesign-composer" aria-label="消息输入区">
      <ComposerPrimitive.AttachmentDropzone className="opendesign-composer__dropzone">
        <ComposerPrimitive.Input
          aria-label="发送消息"
          className="opendesign-composer__input"
          placeholder="发个消息……（@ to mention，/ 用于命令）"
        />
        <div className="opendesign-composer__toolbar" aria-label="输入工具栏">
          <div className="opendesign-composer__toolbar-left">
            <ComposerPrimitive.AddAttachment aria-label="添加附件" className="chat-icon-button">
              <Plus aria-hidden="true" size={18} />
            </ComposerPrimitive.AddAttachment>
            <ModelSelector />
            <McpConfig threadId={threadId} />
            <div className="opendesign-attachment-list" aria-label="附件列表">
              <ComposerPrimitive.Attachments>
                {() => (
                  <AttachmentPrimitive.Root className="opendesign-attachment-chip">
                    <span className="opendesign-attachment-chip__name">
                      <AttachmentPrimitive.Name />
                    </span>
                    <AttachmentPrimitive.Remove
                      className="opendesign-attachment-chip__remove"
                      aria-label="移除附件"
                    >
                      ×
                    </AttachmentPrimitive.Remove>
                  </AttachmentPrimitive.Root>
                )}
              </ComposerPrimitive.Attachments>
            </div>
          </div>
          <div className="opendesign-composer__toolbar-right">
            <ComposerPrimitive.Dictate aria-label="语音输入" className="chat-icon-button">
              <Mic aria-hidden="true" size={16} />
            </ComposerPrimitive.Dictate>
            <AuiIf condition={(state) => !state.thread.isRunning}>
              <ComposerPrimitive.Send aria-label="发送消息" className="chat-icon-button opendesign-send-button">
                <ArrowUp aria-hidden="true" size={17} />
              </ComposerPrimitive.Send>
            </AuiIf>
            <AuiIf condition={(state) => state.thread.isRunning}>
              <ComposerPrimitive.Cancel aria-label="停止生成" className="chat-icon-button opendesign-stop-button">
                <Square aria-hidden="true" size={15} />
              </ComposerPrimitive.Cancel>
            </AuiIf>
          </div>
        </div>
      </ComposerPrimitive.AttachmentDropzone>
    </ComposerPrimitive.Root>
  );
}
