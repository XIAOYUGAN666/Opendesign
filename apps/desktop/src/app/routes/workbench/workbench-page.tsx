import { type ReactNode, useCallback, useRef, useState } from "react";
import {
  Group,
  Panel,
  Separator,
  usePanelRef,
  type PanelSize,
} from "react-resizable-panels";

import { WorkbenchHeader } from "@/app/routes/workbench/workbench-header";
import {
  isArtifactPaneInitiallyOpen,
  useWorkbenchCompactLayout,
} from "@/app/routes/workbench/workbench-responsive-state";
import { ArtifactPane } from "@/features/artifacts/ui/artifact-pane";

const DEFAULT_ARTIFACT_PANE_WIDTH = 360;

function ArtifactSeparator() {
  return (
    <Separator
      aria-label="调整产物区域宽度"
      className="group pointer-events-auto relative w-2 bg-surface-canvas outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      id="artifact-separator"
    >
      <span
        aria-hidden="true"
        className="absolute inset-y-0 left-1/2 w-px -translate-x-1/2 bg-border-default transition-colors group-hover:bg-content-muted"
        data-slot="separator-rule"
      />
    </Separator>
  );
}

export type WorkbenchPageProps = {
  readonly conversation: ReactNode;
  readonly title?: string;
};

export function WorkbenchPage({ conversation, title }: WorkbenchPageProps) {
  const compactLayout = useWorkbenchCompactLayout();
  const [artifactPaneOpen, setArtifactPaneOpen] = useState(() =>
    isArtifactPaneInitiallyOpen(),
  );
  const [artifactPaneWidth, setArtifactPaneWidth] = useState(
    DEFAULT_ARTIFACT_PANE_WIDTH,
  );
  const artifactPanelRef = usePanelRef();
  const artifactPaneWidthRef = useRef(DEFAULT_ARTIFACT_PANE_WIDTH);

  const rememberArtifactPaneWidth = useCallback((size: PanelSize) => {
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

  return (
    <main
      aria-label="工作台"
      className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-surface-canvas"
    >
      <WorkbenchHeader
        artifactPaneOpen={artifactPaneOpen}
        onArtifactPaneOpenChange={setArtifactPaneOpenSafely}
        title={title}
      />
      <div className="relative min-h-0 min-w-0 flex-1">
        {compactLayout ? (
          <>
            <div
              className="h-full min-w-0"
              data-min-size="560px"
              data-testid="conversation"
            >
              {conversation}
            </div>
            {artifactPaneOpen ? (
              <div
                className="pointer-events-none absolute inset-0 z-10 min-w-0"
                data-layout="overlay"
                data-testid="artifact-overlay"
              >
                <Group
                  className="h-full min-w-0"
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
                    defaultSize={`${artifactPaneWidth}px`}
                    groupResizeBehavior="preserve-pixel-size"
                    id="artifacts"
                    maxSize="560px"
                    minSize="280px"
                    onResize={rememberArtifactPaneWidth}
                    panelRef={artifactPanelRef}
                  >
                    <ArtifactPane onClose={closeArtifactPane} />
                  </Panel>
                </Group>
              </div>
            ) : null}
          </>
        ) : (
          <Group
            className="h-full min-w-0"
            id="workbench-split"
            orientation="horizontal"
          >
            <Panel
              className="h-full min-w-0"
              data-min-size="560px"
              id="conversation"
              minSize="560px"
            >
              {conversation}
            </Panel>
            {artifactPaneOpen ? (
              <>
                <ArtifactSeparator />
                <Panel
                  className="h-full min-w-0"
                  data-max-size="560px"
                  data-min-size="280px"
                  defaultSize={`${artifactPaneWidth}px`}
                  groupResizeBehavior="preserve-pixel-size"
                  id="artifacts"
                  maxSize="560px"
                  minSize="280px"
                  onResize={rememberArtifactPaneWidth}
                  panelRef={artifactPanelRef}
                >
                  <ArtifactPane onClose={closeArtifactPane} />
                </Panel>
              </>
            ) : null}
          </Group>
        )}
      </div>
    </main>
  );
}
