import { useState, type RefObject } from "react";
import { ThreadList } from "@/components/assistant-ui/thread-list";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { useAppNavigation } from "@/navigation/AppNavigation";
import { useAui } from "@assistant-ui/react";
import {
  ChevronDownIcon,
  HistoryIcon,
  OrbitIcon,
  PlusIcon,
  SettingsIcon,
} from "lucide-react";

const primaryNavButtonClass =
  "grid h-8 w-full grid-cols-[1.25rem_minmax(0,1fr)_auto] items-center gap-2 rounded-md px-2.5 text-left text-sm font-normal";

type PrimarySidebarProps = {
  settingsOpen: boolean;
  onOpenSettings: () => void;
  settingsButtonRef: RefObject<HTMLButtonElement | null>;
};

export function PrimarySidebar({
  settingsOpen,
  onOpenSettings,
  settingsButtonRef,
}: PrimarySidebarProps) {
  const navigation = useAppNavigation();
  const aui = useAui();
  const [historyOpen, setHistoryOpen] = useState(true);

  const newChat = () => {
    const threadId = crypto.randomUUID();
    aui.threads().switchToThread(threadId);
    navigation.openChat(threadId);
  };

  return (
    <nav
      aria-label="主导航"
      className="primary-sidebar flex h-full min-h-0 w-[var(--primary-sidebar-width)] shrink-0 flex-col overflow-hidden border-r bg-chrome text-chrome-foreground"
    >
      <div className="flex min-h-0 flex-1 flex-col gap-1 p-2">
        <Button
          type="button"
          variant="ghost"
          className={primaryNavButtonClass}
          onClick={newChat}
        >
          <span className="flex size-5 items-center justify-center rounded-full bg-muted/80 text-foreground shadow-sm ring-1 ring-foreground/5">
            <PlusIcon className="size-3.5" aria-hidden="true" />
          </span>
          <span className="truncate">新建任务</span>
        </Button>
        <Button
          type="button"
          variant="ghost"
          aria-current={
            navigation.location.surface === "plugins" ? "page" : undefined
          }
          className={cn(
            primaryNavButtonClass,
            navigation.location.surface === "plugins" && "bg-muted",
          )}
          onClick={() => navigation.openPlugin()}
        >
          <span className="flex size-5 items-center justify-center">
            <OrbitIcon className="size-4" aria-hidden="true" />
          </span>
          <span className="truncate">连接器</span>
        </Button>

        <Collapsible
          open={historyOpen}
          onOpenChange={setHistoryOpen}
          className="flex min-h-0 flex-1 flex-col"
        >
          <CollapsibleTrigger
            render={
              <Button
                type="button"
                variant="ghost"
                aria-expanded={historyOpen}
                className={primaryNavButtonClass}
              />
            }
          >
            <span className="flex size-5 items-center justify-center">
              <HistoryIcon className="size-4" aria-hidden="true" />
            </span>
            <span className="truncate">历史记录</span>
            <ChevronDownIcon
              className={cn(
                "size-3.5 transition-transform",
                !historyOpen && "-rotate-90",
              )}
            />
          </CollapsibleTrigger>
          {historyOpen ? (
            <CollapsibleContent className="min-h-0 flex-1 overflow-y-auto">
              <ThreadList
                onCurrentThreadRemoved={() => navigation.openChat()}
                onSelectThread={(threadId) => navigation.openChat(threadId)}
              />
            </CollapsibleContent>
          ) : null}
        </Collapsible>
      </div>

      <div className="shrink-0 border-t p-2">
        <Button
          ref={settingsButtonRef}
          type="button"
          variant="ghost"
          aria-expanded={settingsOpen}
          className="h-8 w-full justify-start gap-2 rounded-md px-2.5 text-sm font-normal"
          onClick={onOpenSettings}
        >
          <SettingsIcon className="size-4" aria-hidden="true" />
          设置
        </Button>
      </div>
    </nav>
  );
}
