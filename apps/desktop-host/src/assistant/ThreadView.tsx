import { Thread } from "@/components/assistant-ui/thread";
import { ThreadModelSelector } from "./ThreadModelSelector";

export function ThreadView() {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <header className="flex h-12 shrink-0 items-center justify-end border-b px-4">
        <ThreadModelSelector />
      </header>
      <div className="min-h-0 flex-1">
        <Thread />
      </div>
    </div>
  );
}
