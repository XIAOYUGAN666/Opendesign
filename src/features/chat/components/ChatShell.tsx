import type { ReactNode } from "react";
import { CheckCircle2, Loader2, PanelLeft } from "lucide-react";

export type ChatShellProps = {
  activeThreadId: string | null;
  composer: ReactNode;
  conversation: ReactNode;
  isLoading: boolean;
  shortThreadId: (threadId: string | null) => string;
  sidebar: ReactNode;
  taskBoard: ReactNode;
};

export function ChatShell({
  activeThreadId,
  composer,
  conversation,
  isLoading,
  shortThreadId,
  sidebar,
  taskBoard,
}: ChatShellProps) {
  return (
    <section className="langgraph-chat-layout" aria-label="OpenDesign Workbench">
      {sidebar}

      <main className="chat-main-content" aria-label="Conversation workspace">
        <header className="chat-header">
          <div className="chat-header-title">
            <PanelLeft size={18} />
            <div>
              <span>Workbench</span>
              <h1>OpenDesign Agent</h1>
            </div>
          </div>
          <div className="chat-header-status" aria-live="polite">
            <div className={`status-badge ${isLoading ? "is-running" : "is-ready"}`}>
              {isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
              <span>{isLoading ? "streaming" : "ready"}</span>
            </div>
            <div className="chat-header-id">{shortThreadId(activeThreadId)}</div>
          </div>
        </header>

        {conversation}
        {composer}
      </main>

      {taskBoard}
    </section>
  );
}
