import { Archive, MessageSquareText, Plus, Trash2 } from "lucide-react";
import { ThreadListItemPrimitive, ThreadListPrimitive } from "@assistant-ui/react";

export function ThreadSidebar() {
  return (
    <ThreadListPrimitive.Root className="opendesign-chat__sidebar" aria-label="会话侧边栏">
      <div className="opendesign-chat__brand">
        <MessageSquareText aria-hidden="true" size={20} />
        <span>助理UI用户界面</span>
      </div>
      <ThreadListPrimitive.New className="opendesign-thread-new" aria-label="新讨论串">
        <Plus aria-hidden="true" size={18} />
        <span>新讨论串</span>
      </ThreadListPrimitive.New>
      <nav className="opendesign-thread-nav" aria-label="会话列表">
        <p className="opendesign-thread-nav__label">现在</p>
        <ThreadListPrimitive.Items>
          {() => (
            <ThreadListItemPrimitive.Root className="opendesign-thread-item">
              <ThreadListItemPrimitive.Trigger className="opendesign-thread-item__trigger">
                <ThreadListItemPrimitive.Title />
              </ThreadListItemPrimitive.Trigger>
              <ThreadListItemPrimitive.Archive className="chat-icon-button" aria-label="归档会话">
                <Archive aria-hidden="true" size={14} />
              </ThreadListItemPrimitive.Archive>
              <ThreadListItemPrimitive.Delete className="chat-icon-button" aria-label="删除会话">
                <Trash2 aria-hidden="true" size={14} />
              </ThreadListItemPrimitive.Delete>
            </ThreadListItemPrimitive.Root>
          )}
        </ThreadListPrimitive.Items>
      </nav>
    </ThreadListPrimitive.Root>
  );
}
