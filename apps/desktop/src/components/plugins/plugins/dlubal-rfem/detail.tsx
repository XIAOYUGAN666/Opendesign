import { PluginStatus } from "@/components/plugins/plugins/plugin-status";
import type { PluginViewV2 } from "@/lib/plugins/generated/host-contract.v3";
// Preserved leaf; active package actions are composed by PluginDetail.
export function DlubalRfemDetail({
  plugin,
}: {
  readonly plugin: PluginViewV2;
}) {
  return <PluginStatus plugin={plugin} />;
}
