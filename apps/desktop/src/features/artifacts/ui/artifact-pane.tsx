import { ArtifactViewport } from "@/features/artifacts/ui/artifact-viewport";

export type ArtifactPaneProps = {
  readonly open?: boolean;
};

export function ArtifactPane({ open = true }: ArtifactPaneProps) {
  return (
    <aside
      aria-label="产物区域"
      aria-hidden={!open}
      className="bg-card text-card-foreground flex h-full min-w-0 flex-col"
      data-state={open ? "open" : "closed"}
    >
      <header className="flex h-10 shrink-0 items-center border-b border-border px-4">
        <h2 className="text-sm font-medium">产物</h2>
      </header>
      <ArtifactViewport />
    </aside>
  );
}
