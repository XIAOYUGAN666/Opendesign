import type { ReactNode } from "react";

import { ArtifactHeader } from "@/components/chat/artifact/artifact-header";

export default function ArtifactLayout({ children }: { children: ReactNode }) {
  return (
    <aside
      aria-label="产物区域"
      className="bg-card text-card-foreground flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      <ArtifactHeader />
      <div className="min-h-0 min-w-0 flex-1 overflow-auto">
        <div
          data-slot="artifact-page"
          className="mx-auto flex min-h-full w-full min-w-[min(100%,18rem)] max-w-5xl"
        >
          {children}
        </div>
      </div>
    </aside>
  );
}
