"use client";

import {
  type ReactNode,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  Group,
  Panel,
  Separator,
  usePanelRef,
  type PanelSize,
} from "react-resizable-panels";

import { WorkbenchHeader } from "@/app/_workbench/workbench-header";
import {
  isArtifactPaneInitiallyOpen,
  useWorkbenchCompactLayout,
} from "@/app/_workbench/workbench-responsive-state";
import { ArtifactPane } from "@/features/artifacts/ui/artifact-pane";
import { cn } from "@/lib/utils";

const DEFAULT_ARTIFACT_PANE_WIDTH = 360;

function ArtifactSeparator({ open = true }: { readonly open?: boolean }) {
  const separatorRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (separatorRef.current) {
      separatorRef.current.tabIndex = open ? 0 : -1;
    }
  }, [open]);

  return (
    <Separator
      aria-label="调整产物区域宽度"
      aria-hidden={!open || undefined}
      className={cn(
        "group relative bg-background outline-none focus-visible:ring-2 focus-visible:ring-ring",
        open
          ? "pointer-events-auto -mx-1 w-2"
          : "pointer-events-none w-0 overflow-hidden",
      )}
      data-disabled={!open ? "true" : undefined}
      elementRef={separatorRef}
      id="artifact-separator"
      inert={!open}
    >
      <span
        aria-hidden="true"
        className={cn(
          "absolute inset-y-0 left-1/2 w-px -translate-x-1/2 bg-border transition-colors group-hover:bg-muted-foreground",
          !open && "opacity-0",
        )}
        data-slot="separator-rule"
      />
    </Separator>
  );
}

export type WorkbenchPageProps = {
  readonly chat: ReactNode;
  readonly title?: string;
  /**
   * Optional deterministic fixture controls. Production routes leave these
   * unset so the responsive media query remains the source of truth.
   */
  readonly compactLayout?: boolean;
  readonly initialArtifactPaneOpen?: boolean;
};

export function WorkbenchPage({
  chat,
  title,
  compactLayout: compactLayoutOverride,
  initialArtifactPaneOpen,
}: WorkbenchPageProps) {
  const mediaCompactLayout = useWorkbenchCompactLayout();
  const compactLayout = compactLayoutOverride ?? mediaCompactLayout;
  const [artifactPaneOpen, setArtifactPaneOpen] = useState(
    () => initialArtifactPaneOpen ?? isArtifactPaneInitiallyOpen(),
  );
  const [artifactPaneWidth, setArtifactPaneWidth] = useState(
    DEFAULT_ARTIFACT_PANE_WIDTH,
  );
  const artifactPanelRef = usePanelRef();
  const artifactPaneWidthRef = useRef(DEFAULT_ARTIFACT_PANE_WIDTH);

  const rememberArtifactPaneWidth = useCallback((size: PanelSize) => {
    if (size.inPixels <= 0) return;
    const width = Math.min(560, Math.max(280, size.inPixels));
    artifactPaneWidthRef.current = width;
    setArtifactPaneWidth(width);
  }, []);

  const closeArtifactPane = useCallback(() => {
    const currentSize = artifactPanelRef.current?.getSize();
    if (currentSize) {
      artifactPaneWidthRef.current = currentSize.inPixels;
    }
    setArtifactPaneWidth(
      Math.min(560, Math.max(280, artifactPaneWidthRef.current)),
    );
    setArtifactPaneOpen(false);
  }, [artifactPanelRef]);

  const setArtifactPaneOpenSafely = useCallback(
    (open: boolean) => {
      if (open) {
        setArtifactPaneOpen(true);
      } else {
        closeArtifactPane();
      }
    },
    [closeArtifactPane],
  );

  useEffect(() => {
    const panel = artifactPanelRef.current;
    if (!panel) return;
    if (artifactPaneOpen) {
      panel.expand();
      panel.resize(`${artifactPaneWidthRef.current}px`);
    } else {
      panel.collapse();
    }
  }, [artifactPaneOpen, artifactPanelRef]);

  return (
    <main
      aria-label="工作台"
      className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-background"
    >
      <WorkbenchHeader
        artifactPaneOpen={artifactPaneOpen}
        onArtifactPaneOpenChange={setArtifactPaneOpenSafely}
        title={title}
      />
      <div className="relative min-h-0 min-w-0 flex-1">
        {compactLayout ? (
          <>
            <section
              aria-label="Chat"
              className="h-full min-w-0"
              data-min-size="560px"
              data-testid="chat"
              role="region"
            >
              {chat}
            </section>
            {artifactPaneOpen ? (
              <div
                className="pointer-events-none absolute inset-0 z-10 min-w-0"
                data-layout="overlay"
                data-testid="artifact-overlay"
              >
                <Group
                  className="h-full min-w-0 pr-6"
                  id="workbench-overlay"
                  orientation="horizontal"
                >
                  <Panel
                    className="pointer-events-none h-full min-w-0"
                    id="artifact-overlay-spacer"
                    minSize="0px"
                  />
                  <ArtifactSeparator />
                  <Panel
                    className="pointer-events-auto h-full min-w-0 shadow-lg"
                    data-max-size="560px"
                    data-min-size="280px"
                    data-remembered-width={artifactPaneWidth}
                    defaultSize={`${artifactPaneWidth}px`}
                    groupResizeBehavior="preserve-pixel-size"
                    id="artifacts"
                    maxSize="560px"
                    minSize="280px"
                    onResize={rememberArtifactPaneWidth}
                    panelRef={artifactPanelRef}
                  >
                    <ArtifactPane open={artifactPaneOpen} />
                  </Panel>
                </Group>
              </div>
            ) : null}
          </>
        ) : (
          <Group
            className="h-full min-w-0 px-8"
            id="workbench-split"
            orientation="horizontal"
          >
            <Panel
              className="h-full min-w-0"
              data-min-size="560px"
              id="chat"
              minSize="560px"
            >
              <div
                aria-label="Chat"
                className="h-full w-full max-w-[48rem] px-1"
                role="region"
              >
                {chat}
              </div>
            </Panel>
            <ArtifactSeparator open={artifactPaneOpen} />
            <Panel
              className="h-full min-w-0"
              collapsible
              collapsedSize="0px"
              data-max-size="560px"
              data-min-size="280px"
              data-remembered-width={artifactPaneWidth}
              defaultSize={`${artifactPaneWidth}px`}
              groupResizeBehavior="preserve-pixel-size"
              id="artifacts"
              maxSize="560px"
              minSize="280px"
              onResize={rememberArtifactPaneWidth}
              panelRef={artifactPanelRef}
            >
              <ArtifactPane open={artifactPaneOpen} />
            </Panel>
          </Group>
        )}
      </div>
    </main>
  );
}
