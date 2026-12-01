import type { ReactNode } from "react";

import { SidePanelHeader } from "@/features/chat/components/sidepanel/sidepanel-header";

export default function SidePanelLayout({ children }: { children: ReactNode }) {
  return (
    <aside
      aria-label="子智能体会话"
      className="bg-card text-card-foreground flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      <SidePanelHeader />
      <div className="min-h-0 min-w-0 flex-1 overflow-hidden">
        <div
          data-slot="sidepanel-page"
          className="mx-auto flex h-full w-full min-w-0 max-w-5xl flex-col"
        >
          {children}
        </div>
      </div>
    </aside>
  );
}
