import type { ReactNode } from "react";
import { useState } from "react";
import { Bot, Download, PanelLeftClose, PanelLeftOpen } from "lucide-react";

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
  composer,
  conversation,
  onExportConversation,
  sidebar,
  taskBoard,
}: ChatShellProps) {
  const [isDesktopSidebarExpanded, setIsDesktopSidebarExpanded] = useState(true);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const sidebarToggleLabel = isDesktopSidebarExpanded ? "隐藏会话栏" : "显示会话栏";

  return (
    <section
      className={`langgraph-chat-layout ${
        isDesktopSidebarExpanded ? "is-sidebar-expanded" : "is-sidebar-collapsed"
      } ${isMobileSidebarOpen ? "is-mobile-sidebar-open" : ""}`}
      aria-label="OpenDesign chat"
    >
      <div className="chat-sidebar-frame" aria-hidden={!isDesktopSidebarExpanded && !isMobileSidebarOpen}>
        {sidebar}
      </div>
      <button
        type="button"
        className="chat-sidebar-backdrop"
        aria-label="关闭会话栏"
        onClick={() => setIsMobileSidebarOpen(false)}
      />

      <main className="chat-main-content" aria-label="Conversation workspace">
        <header className="chat-header">
          <div className="chat-header-left">
            <button
              type="button"
              className="chat-header-icon-button chat-desktop-sidebar-toggle"
              aria-label={sidebarToggleLabel}
              aria-expanded={isDesktopSidebarExpanded}
              title={sidebarToggleLabel}
              onClick={() => setIsDesktopSidebarExpanded((expanded) => !expanded)}
            >
              {isDesktopSidebarExpanded ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
            </button>
            <button
              type="button"
              className="chat-header-icon-button chat-mobile-sidebar-button"
              aria-label="打开会话栏"
              title="打开会话栏"
              onClick={() => setIsMobileSidebarOpen(true)}
            >
              <PanelLeftOpen size={18} />
            </button>
            <div
              className="assistant-selector-pill"
              data-testid="assistant-selector-pill"
              aria-disabled="true"
            >
              <Bot size={16} />
              <span>OpenDesign Agent</span>
            </div>
          </div>

          <div className="chat-header-actions">
            {onExportConversation ? (
              <button
                type="button"
                className="chat-header-icon-button"
                aria-label="复制会话 Markdown"
                title="复制会话 Markdown"
                onClick={onExportConversation}
              >
                <Download size={16} />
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
