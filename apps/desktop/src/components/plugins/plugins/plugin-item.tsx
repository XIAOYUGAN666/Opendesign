import { Box } from "lucide-react";

import {
  Item,
  ItemContent,
  ItemDescription,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import type { PluginViewV2 } from "@/lib/plugins/generated/host-contract.v3";

export function PluginItem({
  plugin,
  onSelect,
}: {
  readonly plugin: PluginViewV2;
  readonly onSelect: () => void;
}) {
  const state = plugin.installationState;
  const installed = state !== "notInstalled";
  const stateText =
    state === "activationPending"
      ? "等待激活"
      : state === "repairRequired"
        ? "需要修复"
        : installed
          ? "已安装"
          : "未安装";
  return (
    <Item
      variant="outline"
      className="h-full cursor-pointer bg-card p-4 text-left hover:bg-accent/50"
      render={<button type="button" onClick={onSelect} />}
    >
      <ItemMedia variant="icon" className="rounded-lg bg-muted p-2">
        <Box aria-hidden="true" className="size-5" />
      </ItemMedia>
      <ItemContent className="min-w-0">
        <ItemTitle>{plugin.displayName}</ItemTitle>
        <ItemDescription>
          {plugin.description ?? plugin.presentation.description}
        </ItemDescription>
        <p className="text-xs text-muted-foreground">
          {plugin.presentation.category}
          {(plugin.pluginVersion ?? plugin.presentation.version)
            ? ` · ${plugin.pluginVersion ?? plugin.presentation.version}`
            : ""}
          {plugin.presentation.author ? ` · ${plugin.presentation.author}` : ""}
        </p>
      </ItemContent>
      <span aria-hidden="true" className="text-lg text-muted-foreground">
        {installed ? "✔" : "＋"}
      </span>
      <span className="sr-only">{stateText}</span>
    </Item>
  );
}
