"use client";

import { useState } from "react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginViewV2 } from "@/lib/plugins/generated/host-contract.v3";

const linkLabels: Record<string, string> = {
  websiteURL: "网站",
  supportURL: "支持",
  privacyPolicyURL: "隐私政策",
  termsOfServiceURL: "服务条款",
};
export function PluginCapabilities({ plugin }: { plugin: PluginViewV2 }) {
  const { resolvedTheme } = useTheme();
  const ui = plugin.presentation.interface;
  if (!ui?.capabilities.length) return null;
  const color =
    (resolvedTheme === "dark" ? ui.brandColorDark : undefined) ?? ui.brandColor;
  return (
    <div className="flex flex-wrap gap-2">
      {ui.capabilities.map((label) => (
        <Badge key={label} variant="outline">
          <span
            className="mr-1 size-1.5 rounded-full"
            style={{ backgroundColor: color ?? undefined }}
          />
          {label}
        </Badge>
      ))}
    </div>
  );
}

export function PluginLinks({
  plugin,
  client,
}: {
  plugin: PluginViewV2;
  client: PluginHostClient;
}) {
  const [error, setError] = useState(false);
  const ui = plugin.presentation.interface;
  if (!ui || !Object.keys(ui.links).length) return null;
  return (
    <div className="flex flex-col gap-2">
      <nav aria-label="插件链接" className="flex flex-wrap gap-1">
        {Object.keys(ui.links).map((linkRole) => (
          <Button
            key={linkRole}
            size="sm"
            variant="link"
            onClick={() => {
              setError(false);
              void client
                .openLink({
                  packageId: plugin.packageId,
                  presentationDigest: ui.presentationDigest,
                  linkRole,
                })
                .catch(() => setError(true));
            }}
          >
            {linkLabels[linkRole] ?? linkRole}
          </Button>
        ))}
      </nav>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          无法打开插件链接，请刷新后重试。
        </p>
      ) : null}
    </div>
  );
}
