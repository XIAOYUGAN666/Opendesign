"use client";

import { useEffect, useRef, useState, type ComponentProps } from "react";

import { CatalogBreadcrumb } from "@/components/plugins/catalog-header";
import { pluginConnectionStatus } from "@/lib/plugins/plugin-error-guidance";
import { catalogEntryStatus } from "@/lib/plugins/catalog-model";
import { PluginDetail } from "./plugin-detail";
import { PluginIcon } from "./plugin-icon";
import type { InitialConfigurationIntent } from "./plugin-detail-types";

export function PluginDetailPage({
  onClose,
  ...detail
}: ComponentProps<typeof PluginDetail> & { readonly onClose: () => void }) {
  const [actionsTarget, setActionsTarget] = useState<HTMLDivElement | null>(
    null,
  );
  const [intent, setIntent] = useState<InitialConfigurationIntent | null>(null);
  const [interactive, setInteractive] = useState(true);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, [detail.plugin.packageId]);
  const [content, setContent] = useState<HTMLDivElement | null>(null);
  const lastInteractive = useRef(true);
  const isInteractive = () =>
    !!content &&
    !content.closest(
      '[aria-hidden="true"], [inert], [data-nested-dialog-open]',
    );
  useEffect(() => {
    if (!content) return;
    const observer = new MutationObserver(() => {
      const available = !content.closest(
        '[aria-hidden="true"], [inert], [data-nested-dialog-open]',
      );
      if (lastInteractive.current === available) return;
      lastInteractive.current = available;
      setInteractive(available);
      if (!available) setIntent(null);
    });
    for (
      let element: HTMLElement | null = content;
      element;
      element = element.parentElement
    ) {
      observer.observe(element, {
        attributes: true,
        attributeFilter: ["aria-hidden", "inert", "data-nested-dialog-open"],
      });
    }
    return () => observer.disconnect();
  }, [content]);
  return (
    <div ref={setContent} className="flex h-full min-h-0 flex-col">
      <CatalogBreadcrumb
        kind="plugin"
        title={detail.plugin.displayName}
        onBack={onClose}
      />
      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-8 [scrollbar-gutter:stable] lg:px-8">
        <div className="mx-auto max-w-6xl space-y-8">
          <header className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex min-w-0 items-center gap-3">
              <PluginIcon plugin={detail.plugin} className="size-10" />
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h1
                    ref={heading}
                    tabIndex={-1}
                    className="text-heading-medium"
                  >
                    {detail.plugin.displayName}
                  </h1>
                  {(() => {
                    const status = catalogEntryStatus({
                      kind: "plugin",
                      plugin: detail.plugin,
                    });
                    return status ? (
                      <span
                        title={pluginConnectionStatus(detail.plugin)}
                        className="flex items-center gap-1 text-body-small text-muted-foreground"
                      >
                        <span
                          className={`size-1.5 rounded-full ${status.tone === "success" ? "bg-[var(--ds-icon-success)]" : "bg-[var(--ds-icon-subtle)]"}`}
                        />
                        {status.label}
                        {detail.plugin.softwareConnection?.lastVerifiedAt ? (
                          <span className="ml-2">
                            {detail.plugin.softwareConnection.state ===
                            "connected"
                              ? "连接于"
                              : "上次连接"}{" "}
                            {new Date(
                              detail.plugin.softwareConnection.lastVerifiedAt *
                                1000,
                            ).toLocaleTimeString()}
                          </span>
                        ) : null}
                      </span>
                    ) : null;
                  })()}
                </div>
                <p className="text-body text-muted-foreground">
                  {detail.plugin.description ??
                    detail.plugin.presentation.description}
                </p>
              </div>
            </div>
            <div
              ref={setActionsTarget}
              className="flex flex-wrap items-center gap-2"
            />
          </header>
          <PluginDetail
            {...detail}
            actionsTarget={actionsTarget}
            interactive={interactive}
            onInitialConfigurationIntent={(value) => {
              if (isInteractive()) setIntent(value);
            }}
            onInteractivityChange={(value) => {
              lastInteractive.current = value;
              setInteractive(value);
              if (!value) setIntent(null);
            }}
            configurationIntent={intent}
            onConfigurationIntentConsumed={() => setIntent(null)}
          />
        </div>
      </div>
    </div>
  );
}
