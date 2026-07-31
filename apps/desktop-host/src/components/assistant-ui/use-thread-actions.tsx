import { useAssistantRuntime } from "@assistant-ui/react";
import { useState } from "react";
import {
  isThreadUnread,
  withThreadUnread,
} from "@/assistant/threadCatalogMetadata";
import {
  ThreadDeleteDialog,
  ThreadRenameDialog,
  type ThreadActionTarget,
} from "./thread-action-dialogs";

export function useThreadActions() {
  const runtime = useAssistantRuntime();
  const [renameTarget, setRenameTarget] = useState<ThreadActionTarget>();
  const [deleteTarget, setDeleteTarget] = useState<ThreadActionTarget>();

  const getItem = (threadId: string) => runtime.threads.getItemById(threadId);

  const updateUnread = async (threadId: string, unread: boolean) => {
    const item = getItem(threadId);
    const custom = item.getState().custom;
    if (isThreadUnread(custom) === unread) return;
    await item.updateCustom(withThreadUnread(custom, unread));
  };

  const archive = async (threadId: string) => {
    await getItem(threadId).archive();
  };

  const unarchive = async (threadId: string) => {
    await getItem(threadId).unarchive();
  };

  const deleteThread = async (target: ThreadActionTarget) => {
    await getItem(target.id).delete();
  };

  const rename = async (target: ThreadActionTarget, title: string) => {
    await getItem(target.id).rename(title);
  };

  return {
    archive,
    deleteThread,
    dialogs: (
      <>
        <ThreadRenameDialog
          target={renameTarget}
          onOpenChange={(open) => !open && setRenameTarget(undefined)}
          onRename={rename}
        />
        <ThreadDeleteDialog
          target={deleteTarget}
          onOpenChange={(open) => !open && setDeleteTarget(undefined)}
          onDelete={deleteThread}
        />
      </>
    ),
    markRead: (threadId: string) => updateUnread(threadId, false),
    markUnread: (threadId: string) => updateUnread(threadId, true),
    openRename: setRenameTarget,
    requestDelete: setDeleteTarget,
    unarchive,
  };
}
