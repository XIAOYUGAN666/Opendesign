import { useEffect, useRef, useState } from "react";
import { useAssistantRuntime } from "@assistant-ui/react";
import { CheckIcon, TrashIcon, XIcon } from "lucide-react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  THREAD_TITLE_MAX_LENGTH,
  isThreadUnread,
  withThreadUnread,
} from "@/assistant/threadCatalogMetadata";

export type ThreadActionTarget = {
  id: string;
  title: string;
};

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message
    ? error.message
    : "操作未完成，请重试。";
}

export function ThreadRenameDialog({
  target,
  onOpenChange,
  onRename,
}: {
  target: ThreadActionTarget | undefined;
  onOpenChange: (open: boolean) => void;
  onRename: (target: ThreadActionTarget, title: string) => Promise<void>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string>();
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setTitle(target?.title ?? "");
    setError(undefined);
    if (target) {
      queueMicrotask(() => inputRef.current?.focus());
    }
  }, [target]);

  const trimmedTitle = title.trim();
  const invalid =
    !target ||
    !trimmedTitle ||
    trimmedTitle === target.title ||
    trimmedTitle.length > THREAD_TITLE_MAX_LENGTH;

  const handleOpenChange = (open: boolean) => {
    if (!open && !isSubmitting) {
      onOpenChange(false);
    }
  };

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (invalid || !target) return;

    setIsSubmitting(true);
    setError(undefined);
    try {
      await onRename(target, trimmedTitle);
      onOpenChange(false);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={target !== undefined} onOpenChange={handleOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="w-[min(600px,calc(100vw-32px))] max-w-none gap-5 bg-chrome p-6 text-foreground sm:max-w-none"
      >
        <DialogHeader>
          <DialogTitle className="text-xl font-semibold">编辑会话标题</DialogTitle>
          <DialogDescription className="sr-only">
            输入新的会话标题。
          </DialogDescription>
        </DialogHeader>
        <DialogClose
          disabled={isSubmitting}
          render={
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="关闭编辑"
              className="absolute right-3 top-3"
            />
          }
        >
          <XIcon className="size-4" aria-hidden="true" />
        </DialogClose>
        <form onSubmit={submit}>
          <label htmlFor="thread-title" className="sr-only">
            会话标题
          </label>
          <Input
            ref={inputRef}
            id="thread-title"
            value={title}
            disabled={isSubmitting}
            onChange={(event) => setTitle(event.target.value)}
            aria-invalid={Boolean(error) || trimmedTitle.length > THREAD_TITLE_MAX_LENGTH}
            className="h-[62px] rounded-2xl bg-background px-5 text-base dark:bg-background"
          />
          {trimmedTitle.length > THREAD_TITLE_MAX_LENGTH ? (
            <p className="mt-2 text-sm text-destructive" role="alert">
              标题不能超过 {THREAD_TITLE_MAX_LENGTH} 个字符。
            </p>
          ) : null}
          {error ? (
            <p className="mt-2 text-sm text-destructive" role="alert">
              {error}
            </p>
          ) : null}
          <DialogFooter className="mt-5 -mx-6 -mb-6 border-0 bg-transparent px-6 py-4">
            <Button
              type="submit"
              disabled={invalid || isSubmitting}
              className="min-w-16 bg-foreground text-background hover:bg-foreground/90"
            >
              <CheckIcon className="size-4" aria-hidden="true" />
              保存
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function ThreadDeleteDialog({
  target,
  onOpenChange,
  onDelete,
}: {
  target: ThreadActionTarget | undefined;
  onOpenChange: (open: boolean) => void;
  onDelete: (target: ThreadActionTarget) => Promise<void>;
}) {
  const [error, setError] = useState<string>();
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setError(undefined);
    setIsSubmitting(false);
  }, [target]);

  const handleOpenChange = (open: boolean) => {
    if (!open && !isSubmitting) onOpenChange(false);
  };

  const submit = async () => {
    if (!target || isSubmitting) return;
    setIsSubmitting(true);
    setError(undefined);
    try {
      await onDelete(target);
      onOpenChange(false);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AlertDialog open={target !== undefined} onOpenChange={handleOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <div className="flex size-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
            <TrashIcon className="size-5" aria-hidden="true" />
          </div>
          <AlertDialogTitle>永久删除此会话？</AlertDialogTitle>
          <AlertDialogDescription>
            “{target?.title ?? "此会话"}”及其历史消息将被永久删除，无法恢复。
          </AlertDialogDescription>
          {error ? <p className="text-sm text-destructive" role="alert">{error}</p> : null}
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isSubmitting}>取消</AlertDialogCancel>
          <AlertDialogAction
            type="button"
            variant="destructive"
            disabled={isSubmitting}
            onClick={() => void submit()}
          >
            永久删除
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

export function useThreadActions({
  onCurrentThreadRemoved,
}: {
  onCurrentThreadRemoved?: (threadId: string) => void;
} = {}) {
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
    const item = getItem(threadId);
    const isMain = runtime.threads.getState().mainThreadId === threadId;
    await item.archive();
    if (isMain) {
      await runtime.threads.switchToNewThread();
      onCurrentThreadRemoved?.(threadId);
    }
  };

  const unarchive = async (threadId: string) => {
    await getItem(threadId).unarchive();
  };

  const deleteThread = async (target: ThreadActionTarget) => {
    const isMain = runtime.threads.getState().mainThreadId === target.id;
    await getItem(target.id).delete();
    if (isMain) {
      await runtime.threads.switchToNewThread();
      onCurrentThreadRemoved?.(target.id);
    }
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
