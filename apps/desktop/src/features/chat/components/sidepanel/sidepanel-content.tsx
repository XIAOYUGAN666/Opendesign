"use client";
import { useSidePanel, taskSelectionKey } from "./sidepanel-context";
import { ScopedTaskMessages } from "@/features/chat/components/task-presentation";
import {
  ChatTranscript,
  useRunActivityDisclosure,
  type ActivityScopeInput,
} from "@/features/chat/components/run-activity-presentation";
import {
  Empty,
  EmptyHeader,
  EmptyTitle,
  EmptyDescription,
} from "@/components/ui/empty";
import { Button } from "@/components/ui/button";
import { ThreadLoadSkeleton } from "@/features/chat/components/thread-load-view";
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";
function Transcript({
  input,
  viewKey,
}: {
  input: ActivityScopeInput;
  viewKey: string;
}) {
  const panel = useSidePanel();
  const prefs = panel.getViewPreferences(viewKey);
  const disclosure = useRunActivityDisclosure({
    initial: prefs.disclosure,
    onChange: (next) =>
      panel.setViewPreferences(viewKey, {
        ...panel.getViewPreferences(viewKey),
        disclosure: next,
      }),
  });
  return (
    <ChatTranscript
      readOnly
      autoFocus={false}
      disclosure={disclosure}
      activityInput={input}
      viewportPreferences={{
        scrollTop: prefs.scrollTop,
        onScrollTop: (scrollTop) =>
          panel.setViewPreferences(viewKey, {
            ...panel.getViewPreferences(viewKey),
            scrollTop,
          }),
      }}
    />
  );
}
export function SidePanelContent() {
  const panel = useSidePanel();
  if (!panel.selection)
    return (
      <Empty>
        <EmptyHeader>
          <EmptyTitle>尚未选择子智能体</EmptyTitle>
          <EmptyDescription>
            从主标题栏选择一个子智能体查看会话。
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  const selection = panel.selection;
  // UI preferences keep the stable official main-item identity across remote alias promotion.
  const key = taskSelectionKey({
    ...selection,
    threadId: panel.owner.threadId,
  });
  return (
    <ScopedTaskMessages selection={selection}>
      {({ activityInput, evidence, phase, reconnecting, retryRead }) =>
        phase === "loading" ? (
          <ThreadLoadSkeleton readOnly />
        ) : phase === "unconfirmed" ? (
          <Empty>
            <EmptyHeader>
              <EmptyTitle>子智能体记录尚未确认</EmptyTitle>
              <EmptyDescription>
                暂时无法读取会话，任务状态仍以标题栏记录为准。
              </EmptyDescription>
            </EmptyHeader>
            <Button variant="outline" onClick={retryRead}>
              重新读取
            </Button>
          </Empty>
        ) : (
          <div className="flex min-h-0 w-full min-w-0 flex-1 flex-col overflow-hidden">
            {reconnecting && (
              <p
                role="status"
                className="px-4 py-2 text-xs text-muted-foreground"
              >
                正在重新连接原任务
              </p>
            )}
            {evidence ? (
              <ResizablePanelGroup
                orientation="vertical"
                className="min-h-0 w-full min-w-0"
              >
                <ResizablePanel defaultSize="58%" minSize="20%">
                  <div className="flex h-full min-h-0 w-full min-w-0 flex-col overflow-hidden">
                    <Transcript key={key} viewKey={key} input={activityInput} />
                  </div>
                </ResizablePanel>
                <ResizableHandle
                  aria-label="调整子会话与交付区高度"
                  className="cursor-row-resize"
                  withHandle
                />
                <ResizablePanel defaultSize="42%" minSize="20%">
                  <div className="h-full min-h-0 w-full min-w-0 overflow-x-hidden overflow-y-auto">
                    {evidence}
                  </div>
                </ResizablePanel>
              </ResizablePanelGroup>
            ) : (
              <Transcript key={key} viewKey={key} input={activityInput} />
            )}
          </div>
        )
      }
    </ScopedTaskMessages>
  );
}
