import { PanelLeft } from "lucide-react";

import { Composer } from "./Composer";
import { Thread } from "./Thread";
import { ThreadSidebar } from "./ThreadSidebar";

type OpenDesignChatProps = {
  threadId: string;
};

export function OpenDesignChat({ threadId }: OpenDesignChatProps) {
  return (
    <div className="opendesign-chat" aria-label="OpenDesign chat">
      <ThreadSidebar />
      <section className="opendesign-chat__main">
        <header className="opendesign-chat__header">
          <button type="button" className="chat-icon-button" aria-label="显示会话栏">
            <PanelLeft aria-hidden="true" size={16} />
          </button>
          <span>新聊天</span>
        </header>
        <Thread />
        <Composer threadId={threadId} />
      </section>
    </div>
  );
}
