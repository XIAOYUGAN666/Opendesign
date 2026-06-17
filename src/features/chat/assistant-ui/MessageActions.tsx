import { Copy, Download, Pencil, RefreshCw } from "lucide-react";
import { ActionBarPrimitive } from "@assistant-ui/react";

export function MessageActions() {
  return (
    <ActionBarPrimitive.Root className="opendesign-message-actions" hideWhenRunning autohide="not-last">
      <ActionBarPrimitive.Copy aria-label="复制消息" className="chat-icon-button">
        <Copy aria-hidden="true" size={14} />
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Edit aria-label="编辑消息" className="chat-icon-button">
        <Pencil aria-hidden="true" size={14} />
      </ActionBarPrimitive.Edit>
      <ActionBarPrimitive.Reload aria-label="重新生成" className="chat-icon-button">
        <RefreshCw aria-hidden="true" size={14} />
      </ActionBarPrimitive.Reload>
      <ActionBarPrimitive.ExportMarkdown aria-label="导出 Markdown" className="chat-icon-button">
        <Download aria-hidden="true" size={14} />
      </ActionBarPrimitive.ExportMarkdown>
    </ActionBarPrimitive.Root>
  );
}
