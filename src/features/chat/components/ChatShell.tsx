import type { ReactNode } from "react";
import { useState } from "react";
import { CheckCircle2, Download, Loader2, PanelLeft, PanelLeftOpen } from "lucide-react";

export type ChatShellProps = {
  activeThreadId: string | null;
  composer: ReactNode;
  conversation: ReactNode;
  isLoading: boolean;
  onExportConversation?: () => void;
  shortThreadId: (threadId: string | null) => string;
  sidebar: ReactNode;
  taskBoard: ReactNode;
};

export function ChatShell({
  activeThreadId,
  composer,
  conversation,
  isLoading,
  onExportConversation,
  shortThreadId,
  sidebar,
  taskBoard,
}: ChatShellProps) {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  return (
    <section
      className={`langgraph-chat-layout ${isSidebarOpen ? "is-sidebar-open" : ""}`}
      aria-label="OpenDesign Workbench"
    >
      <div className="chat-sidebar-frame">
        {sidebar}
      </div>
      <button
        type="button"
        className="chat-sidebar-backdrop"
        aria-label="关闭历史会话"
        onClick={() => setIsSidebarOpen(false)}
      />

      <main className="chat-main-content" aria-label="Conversation workspace">
        <header className="chat-header">
          <div className="chat-header-title">
            <button
              type="button"
              className="chat-mobile-sidebar-button"
              aria-label="打开历史会话"
              title="打开历史会话"
              onClick={() => setIsSidebarOpen(true)}
            >
              <PanelLeftOpen size={17} />
            </button>
            <PanelLeft size={18} />
            <div>
              <span>工作台</span>
              <h1>OpenDesign Agent</h1>
            </div>
          </div>
          <div className="chat-header-status" aria-live="polite">
            <div className={`status-badge ${isLoading ? "is-running" : "is-ready"}`}>
              {isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
              <span>{isLoading ? "生成中" : "就绪"}</span>
            </div>
            <div className="chat-header-id">{shortThreadId(activeThreadId)}</div>
            {onExportConversation ? (
              <button
                type="button"
                className="chat-header-icon-button"
                aria-label="复制会话 Markdown"
                title="复制会话 Markdown"
                onClick={onExportConversation}
              >
                <Download size={14} />
              </button>
            ) : null}
          </div>
        </header>

        {conversation}
        {composer}
      </main>

      {taskBoard}
    </section>
  );
}
