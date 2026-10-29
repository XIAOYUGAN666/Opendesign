"use client";

import { useState } from "react";
import { useTheme } from "next-themes";
import { Globe } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginViewV3 } from "@/lib/plugins/generated/host-contract.v3";

const linkLabels: Record<string, string> = {
  websiteURL: "网站",
  supportURL: "支持",
  privacyPolicyURL: "隐私政策",
  termsOfServiceURL: "服务条款",
};
export function PluginCapabilities({ plugin }: { plugin: PluginViewV3 }) {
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
  plugin: PluginViewV3;
  client: PluginHostClient;
}) {
  const [error, setError] = useState(false);
  const ui = plugin.presentation.interface;
  if (!ui || !Object.keys(ui.links).length) return null;
  return (
    <>
      {Object.keys(ui.links).map((linkRole) => (
        <div
          key={linkRole}
          className="grid grid-cols-[7rem_minmax(0,1fr)] items-center gap-x-4 text-sm"
        >
          <span className="text-muted-foreground">
            {linkLabels[linkRole] ?? linkRole}
          </span>
          <Button
            aria-label={linkLabels[linkRole] ?? linkRole}
            size="icon"
            variant="ghost"
            className="size-8"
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
            <Globe aria-hidden="true" />
          </Button>
        </div>
      ))}
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          无法打开插件链接，请刷新后重试。
        </p>
      ) : null}
    </>
  );
}
