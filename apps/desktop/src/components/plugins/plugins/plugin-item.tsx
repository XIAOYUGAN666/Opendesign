import { PluginIcon } from "./plugin-icon";

import {
  Item,
  ItemContent,
  ItemDescription,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import type { PluginViewV3 } from "@/lib/plugins/generated/host-contract.v3";
import { pluginConnectionStatus } from "@/lib/plugins/plugin-error-guidance";
import { Badge } from "@/components/ui/badge";

export function PluginItem({
  plugin,
  onSelect,
}: {
  readonly plugin: PluginViewV3;
  readonly onSelect: () => void;
}) {
  const state = plugin.installationState;
  const installed = state !== "notInstalled";
  const stateText = installed ? pluginConnectionStatus(plugin) : "未安装";
  return (
    <Item
      variant="outline"
      className="h-24 flex-nowrap cursor-pointer bg-card p-4 text-left hover:bg-accent/50"
      render={<button type="button" onClick={onSelect} />}
    >
      <ItemMedia className="size-9">
        <PluginIcon plugin={plugin} className="size-full" />
      </ItemMedia>
      <ItemContent className="min-w-0">
        <ItemTitle className="max-w-full">{plugin.displayName}</ItemTitle>
        <ItemDescription>
          {plugin.description ?? plugin.presentation.description}
        </ItemDescription>
      </ItemContent>
      <Badge variant="secondary" className="max-w-40 truncate">
        {stateText}
      </Badge>
    </Item>
  );
}
