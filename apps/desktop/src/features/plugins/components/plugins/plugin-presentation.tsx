"use client";

import { useState } from "react";
import { ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import type { PluginClient } from "@/features/plugins/client";
import type { PluginViewV3 } from "@/features/plugins/view-types";

const links = [
  { role: "websiteURL", label: "网站" },
  { role: "supportURL", label: "支持" },
] as const;

export function PluginInformation({
  plugin,
  client,
}: {
  plugin: PluginViewV3;
  client: PluginClient;
}) {
  const [linkError, setLinkError] = useState(false);
  const presentation = plugin.presentation;
  const ui = presentation.interface;
  const rows = [
    { label: "功能", value: ui?.capabilities.join(", ") },
    { label: "开发者", value: presentation.author },
    { label: "类别", value: presentation.category },
    { label: "版本", value: plugin.pluginVersion ?? presentation.version },
  ];

  return (
    <section aria-labelledby="plugin-information-heading" className="space-y-3">
      <h3 id="plugin-information-heading" className="font-medium">
        信息
      </h3>
      <Separator className="h-px w-full" />
      <dl className="grid grid-cols-[7rem_minmax(0,1fr)] items-center gap-x-4 gap-y-2 text-body">
        {rows.map(({ label, value }) => (
          <div key={label} className="contents">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="min-w-0 break-words">{value || "—"}</dd>
          </div>
        ))}
        {links.map(({ role, label }) => (
          <div key={role} className="contents">
            <dt className="text-muted-foreground">{label}</dt>
            <dd>
              {ui?.links[role] ? (
                <Button
                  aria-label={label}
                  size="icon-sm"
                  variant="ghost"
                  onClick={() => {
                    setLinkError(false);
                    void client
                      .openLink({
                        packageId: plugin.packageId,
                        presentationDigest: ui.presentationDigest,
                        linkRole: role,
                      })
                      .catch(() => setLinkError(true));
                  }}
                >
                  <ExternalLink aria-hidden="true" />
                </Button>
              ) : (
                "—"
              )}
            </dd>
          </div>
        ))}
      </dl>
      {linkError ? (
        <p role="alert" className="text-body text-destructive">
          无法打开插件链接，请刷新后重试。
        </p>
      ) : null}
    </section>
  );
}
