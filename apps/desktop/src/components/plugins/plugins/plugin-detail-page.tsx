"use client";

import { useEffect, useRef, useState, type ComponentProps } from "react";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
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
    <div ref={setContent} className="flex flex-col gap-8">
      <Breadcrumb>
        <BreadcrumbList>
          <BreadcrumbItem>
            <Button aria-label="返回插件" variant="link" onClick={onClose}>
              插件
            </Button>
          </BreadcrumbItem>
          <BreadcrumbSeparator />
          <BreadcrumbItem>
            <BreadcrumbPage>{detail.plugin.displayName}</BreadcrumbPage>
          </BreadcrumbItem>
        </BreadcrumbList>
      </Breadcrumb>
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <PluginIcon plugin={detail.plugin} className="size-10" />
          <div className="min-w-0">
            <h1 ref={heading} tabIndex={-1} className="text-lg font-semibold">
              {detail.plugin.displayName}
            </h1>
            <p className="text-sm text-muted-foreground">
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
  );
}
