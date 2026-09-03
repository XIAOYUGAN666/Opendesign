import type { ReactNode } from "react";

import { ArtifactHeader } from "@/components/chat/artifact/artifact-header";

export default function ArtifactLayout({ children }: { children: ReactNode }) {
  return (
    <aside
      aria-label="产物区域"
      className="bg-card text-card-foreground flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      <ArtifactHeader />
      <div className="min-h-0 min-w-0 flex-1 overflow-auto">{children}</div>
    </aside>
  );
}
