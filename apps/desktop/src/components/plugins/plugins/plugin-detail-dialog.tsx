"use client";

import { X } from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
  type ComponentProps,
  type ReactNode,
} from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { PluginDetail } from "./plugin-detail";

export type InitialConfigurationIntent = {
  readonly packageId: string;
  readonly installOperationId: string;
  readonly requestId: string;
};

export function PluginDetailDialog(
  props: ComponentProps<typeof PluginDetailDialogContent>,
) {
  const identity = `${props.plugin.packageId}\0${props.connection?.agentServerUrl}\0${props.connection?.uiAccessToken}\0${props.connection?.assistantId}`;
  return <PluginDetailDialogContent key={identity} {...props} />;
}

function PluginDetailDialogContent({
  onClose,
  renderConfiguration,
  ...detail
}: ComponentProps<typeof PluginDetail> & {
  readonly onClose: () => void;
  readonly renderConfiguration?: (props: {
    readonly initialIntent: InitialConfigurationIntent | null;
    readonly onInitialIntentConsumed: () => void;
  }) => ReactNode;
}) {
  const [initialIntent, setInitialIntent] =
    useState<InitialConfigurationIntent | null>(null);
  const [interactive, setInteractive] = useState(true);
  const lastInteractive = useRef(true);
  const [content, setContent] = useState<HTMLDivElement | null>(null);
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
      if (!available) setInitialIntent(null);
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
  const discard = () => {
    lastInteractive.current = false;
    setInteractive(false);
    setInitialIntent(null);
  };
  const [actionsTarget, setActionsTarget] = useState<HTMLDivElement | null>(
    null,
  );
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) {
          discard();
          onClose();
        }
      }}
    >
      <DialogContent
        ref={setContent}
        showCloseButton={false}
        className="flex h-[min(90vh,62rem)] w-[min(92vw,100rem)] max-w-none flex-col gap-0 overflow-hidden p-0 sm:max-w-none"
      >
        <header className="flex shrink-0 items-center justify-between gap-4 border-b px-6 py-4">
          <div className="min-w-0">
            <DialogTitle className="truncate text-lg">
              {detail.plugin.displayName}
            </DialogTitle>
            <DialogDescription className="line-clamp-1">
              {detail.plugin.description ??
                detail.plugin.presentation.description}
            </DialogDescription>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <div
              ref={setActionsTarget}
              className="flex flex-wrap items-center justify-end gap-2"
            />
            <DialogClose
              aria-label="关闭详情"
              render={<Button variant="outline" size="icon-sm" />}
            >
              <X aria-hidden="true" />
            </DialogClose>
          </div>
        </header>
        <PluginDetail
          {...detail}
          interactive={interactive}
          onInitialConfigurationIntent={(intent) => {
            if (isInteractive()) setInitialIntent(intent);
          }}
          onInteractivityChange={(value) => {
            lastInteractive.current = value;
            setInteractive(value);
            if (!value) setInitialIntent(null);
          }}
          actionsTarget={actionsTarget}
          insideDialog
          configurationIntent={renderConfiguration ? null : initialIntent}
          onConfigurationIntentConsumed={() => setInitialIntent(null)}
        />
        {renderConfiguration?.({
          initialIntent:
            interactive && initialIntent?.packageId === detail.plugin.packageId
              ? initialIntent
              : null,
          onInitialIntentConsumed: () => setInitialIntent(null),
        })}
      </DialogContent>
    </Dialog>
  );
}
