import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
} from "@assistant-ui/react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";

type ThreadListProps = React.ComponentPropsWithoutRef<"nav">;

function TaskThreadListItem({ archived }: { readonly archived: boolean }) {
  return (
    <ThreadListItemPrimitive.Root className="group flex items-center gap-1 rounded-md px-2 py-1 hover:bg-muted">
      <ThreadListItemPrimitive.Trigger className="min-w-0 flex-1 truncate rounded px-1 py-1 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <ThreadListItemPrimitive.Title fallback="新任务" />
      </ThreadListItemPrimitive.Trigger>
      {archived ? (
        <ThreadListItemPrimitive.Unarchive className="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-background hover:text-foreground">
          恢复
        </ThreadListItemPrimitive.Unarchive>
      ) : (
        <ThreadListItemPrimitive.Archive className="rounded px-1.5 py-1 text-xs text-muted-foreground hover:bg-background hover:text-foreground">
          归档
        </ThreadListItemPrimitive.Archive>
      )}
      <Dialog>
        <DialogTrigger
          render={<Button size="icon-xs" variant="ghost" />}
          aria-label="删除任务"
        >
          删除
        </DialogTrigger>
        <DialogContent showCloseButton={false}>
          <DialogHeader>
            <DialogTitle>永久删除任务？</DialogTitle>
            <DialogDescription>
              将永久删除 Agent Server 上的任务和保留状态，且无法恢复。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose render={<Button variant="outline" />}>
              取消
            </DialogClose>
            <ThreadListItemPrimitive.Delete
              render={<Button variant="destructive" />}
            >
              永久删除
            </ThreadListItemPrimitive.Delete>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </ThreadListItemPrimitive.Root>
  );
}

export function ThreadList({ className, ...props }: ThreadListProps) {
  return (
    <ThreadListPrimitive.Root
      render={
        <nav
          aria-label="工程任务列表"
          className={cn("flex min-h-0 flex-col bg-card", className)}
          {...props}
        />
      }
    >
      <div className="p-3">
        <ThreadListPrimitive.New render={<Button className="w-full" />}>
          新建任务
        </ThreadListPrimitive.New>
      </div>
      <Separator />
      <ScrollArea className="min-h-0 flex-1">
        <section aria-label="当前任务" className="p-2">
          <h2 className="px-2 py-1 text-xs font-medium text-muted-foreground">
            当前任务
          </h2>
          <ThreadListPrimitive.Items>
            {() => <TaskThreadListItem archived={false} />}
          </ThreadListPrimitive.Items>
        </section>
        <section aria-label="已归档任务" className="p-2">
          <h2 className="px-2 py-1 text-xs font-medium text-muted-foreground">
            已归档任务
          </h2>
          <ThreadListPrimitive.Items archived>
            {() => <TaskThreadListItem archived />}
          </ThreadListPrimitive.Items>
        </section>
        <div className="p-2">
          <ThreadListPrimitive.LoadMore
            render={<Button className="w-full" variant="outline" />}
          >
            加载更多
          </ThreadListPrimitive.LoadMore>
        </div>
      </ScrollArea>
    </ThreadListPrimitive.Root>
  );
}
