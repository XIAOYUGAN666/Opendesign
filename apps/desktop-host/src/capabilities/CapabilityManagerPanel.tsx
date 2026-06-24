import { ShieldCheckIcon, ToggleLeftIcon, ToggleRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { CapabilityItem } from "@/lib/capabilityManager";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";
import { groupCapabilitiesByDomain, statusLabel } from "./capabilityDisplay";
import {
  ProviderConnectionDialog,
  type ProviderConnectionRequest,
} from "./ProviderConnectionDialog";

type CapabilityManagerPanelProps = {
  capabilities: CapabilityItem[];
  catalog?: PluginCatalogEntry[];
  isMutating: boolean;
  onToggle: (providerId: string, toolName: string, enabled: boolean) => void;
  onConnectProvider?: (request: ProviderConnectionRequest) => void;
};

export function CapabilityManagerPanel({
  capabilities,
  catalog = [],
  isMutating,
  onToggle,
  onConnectProvider,
}: CapabilityManagerPanelProps) {
  const groups = groupCapabilitiesByDomain(capabilities);
  const domains = Object.keys(groups).sort();

  return (
    <div className="max-h-[min(70vh,36rem)] overflow-y-auto">
      <div className="grid gap-3">
        {onConnectProvider ? (
          <ProviderConnectionDialog
            catalog={catalog}
            disabled={isMutating}
            onConnect={onConnectProvider}
          />
        ) : null}
        {domains.map((domain) => (
          <section key={domain} className="space-y-2">
            <div className="flex items-center justify-between gap-3">
              <h3 className="text-xs font-medium uppercase tracking-normal text-muted-foreground">
                {domain}
              </h3>
              <span className="text-xs text-muted-foreground">
                {groups[domain].filter((item) => item.enabled).length}/
                {groups[domain].length}
              </span>
            </div>
            <ul className="space-y-1.5">
              {groups[domain].map((item) => (
                <li
                  key={`${item.providerId}:${item.toolName}`}
                  className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 rounded-md border border-border/60 px-2.5 py-2"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate text-sm font-medium">
                        {item.displayName}
                      </span>
                      {item.approvalRequired ? (
                        <ShieldCheckIcon
                          aria-label="需要审批"
                          className="size-3.5 text-amber-600"
                        />
                      ) : null}
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                      <span>{item.providerName}</span>
                      <span>{statusLabel(item.providerStatus)}</span>
                      <span>{item.action}</span>
                      <span>{item.risk}</span>
                      {item.unavailableReason !== "available" ? (
                        <span>{item.unavailableReason}</span>
                      ) : null}
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="icon-xs"
                    variant={item.enabled ? "outline" : "secondary"}
                    disabled={isMutating}
                    aria-label={`${item.enabled ? "禁用" : "启用"} ${
                      item.displayName
                    }`}
                    onClick={() =>
                      onToggle(item.providerId, item.toolName, !item.enabled)
                    }
                  >
                    {item.enabled ? (
                      <ToggleRightIcon className="size-4" />
                    ) : (
                      <ToggleLeftIcon className="size-4" />
                    )}
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        ))}
        {capabilities.length === 0 ? (
          <p className="rounded-md border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
            暂无能力
          </p>
        ) : null}
      </div>
    </div>
  );
}
