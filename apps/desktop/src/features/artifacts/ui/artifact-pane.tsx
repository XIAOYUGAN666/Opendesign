import { X } from "lucide-react";

import { Button } from "@/components/ui/button";

export type ArtifactPaneProps = {
  readonly onClose: () => void;
};

export function ArtifactPane({ onClose }: ArtifactPaneProps) {
  return (
    <aside
      aria-label="产物区域"
      className="flex h-full min-w-0 flex-col bg-surface-panel"
    >
      <header className="flex h-12 shrink-0 items-center border-b border-border-subtle px-4">
        <h2 className="text-sm font-medium">产物</h2>
        <Button
          aria-label="关闭产物区域"
          className="ml-auto"
          onClick={onClose}
          size="icon-sm"
          variant="ghost"
        >
          <X aria-hidden="true" />
        </Button>
      </header>
      <div className="grid min-h-0 flex-1 place-items-center px-6 text-center">
        <p className="text-sm text-content-muted">相关产物将在这里打开</p>
      </div>
    </aside>
  );
}
