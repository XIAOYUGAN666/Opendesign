export function ArtifactViewport() {
  return (
    <div
      className="grid min-h-0 flex-1 place-items-center px-6 text-center"
      data-slot="artifact-viewport"
    >
      <p className="text-sm text-muted-foreground">相关产物将在这里打开</p>
    </div>
  );
}
