import { Box, ChevronRight } from "lucide-react";

import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

export function PluginCard({
  plugin,
  selected,
  onSelect,
}: {
  readonly plugin: PluginViewV1;
  readonly selected: boolean;
  readonly onSelect: () => void;
}) {
  return (
    <button
      aria-current={selected ? "page" : undefined}
      className="flex w-full items-center gap-3 rounded-lg border bg-card p-4 text-left transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-current-page:border-primary"
      onClick={onSelect}
      type="button"
    >
      <span className="rounded-md bg-primary/10 p-2 text-primary">
        <Box aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{plugin.displayName}</span>
        <span className="block text-sm text-muted-foreground">
          {plugin.pluginVersion ? `版本 ${plugin.pluginVersion}` : "未安装"}
        </span>
      </span>
      <ChevronRight
        aria-hidden="true"
        className="size-4 text-muted-foreground"
      />
    </button>
  );
}
