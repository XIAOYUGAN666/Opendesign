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
  PlugIcon,
  PlusIcon,
  SettingsIcon,
} from "lucide-react";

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
    aui.threads().switchToNewThread();
    navigation.openChat();
  };

  return (
    <nav
      aria-label="主导航"
      className="primary-sidebar flex w-[var(--primary-sidebar-width)] shrink-0 flex-col border-r bg-chrome text-chrome-foreground"
    >
      <div className="flex min-h-0 flex-1 flex-col gap-1 p-2">
        <Button
          type="button"
          variant="ghost"
          className="h-8 justify-start gap-2 rounded-md px-2.5 text-sm font-normal"
          onClick={newChat}
        >
          <PlusIcon className="size-4" />
          New chat
        </Button>
        <Button
          type="button"
          variant="ghost"
          aria-current={
            navigation.location.surface === "plugins" ? "page" : undefined
          }
          className={cn(
            "h-8 justify-start gap-2 rounded-md px-2.5 text-sm font-normal",
            navigation.location.surface === "plugins" && "bg-muted",
          )}
          onClick={() => navigation.openPlugin()}
        >
          <PlugIcon className="size-4" />
          插件
        </Button>

        <Collapsible open={historyOpen} onOpenChange={setHistoryOpen}>
          <CollapsibleTrigger
            render={
              <Button
                type="button"
                variant="ghost"
                aria-expanded={historyOpen}
                className="mt-3 h-8 w-full justify-between rounded-md px-2.5 text-xs font-medium text-muted-foreground"
              />
            }
          >
            历史记录
            <ChevronDownIcon
              className={cn(
                "size-3.5 transition-transform",
                !historyOpen && "-rotate-90",
              )}
            />
          </CollapsibleTrigger>
          {historyOpen ? (
            <CollapsibleContent className="min-h-0 flex-1 overflow-y-auto">
              <ThreadList onSelectThread={(threadId) => navigation.openChat(threadId)} />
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
