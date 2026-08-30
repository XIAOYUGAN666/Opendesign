import { useAuiState } from "@assistant-ui/react";
import { PanelRightClose, PanelRightOpen } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useOptionalConversationAvailability } from "@/features/conversation/runtime/conversation-availability";

export type WorkbenchHeaderProps = {
  readonly artifactPaneOpen: boolean;
  readonly onArtifactPaneOpenChange: (open: boolean) => void;
  readonly title?: string;
};

export function WorkbenchHeader({
  artifactPaneOpen,
  onArtifactPaneOpenChange,
  title,
}: WorkbenchHeaderProps) {
  const availability = useOptionalConversationAvailability();

  if (availability && availability.status !== "unavailable") {
    return (
      <RuntimeWorkbenchHeader
        artifactPaneOpen={artifactPaneOpen}
        onArtifactPaneOpenChange={onArtifactPaneOpenChange}
        fallbackTitle={title}
      />
    );
  }

  return (
    <WorkbenchHeaderContent
      artifactPaneOpen={artifactPaneOpen}
      onArtifactPaneOpenChange={onArtifactPaneOpenChange}
      title={title}
    />
  );
}

function RuntimeWorkbenchHeader({
  artifactPaneOpen,
  onArtifactPaneOpenChange,
  fallbackTitle,
}: Omit<WorkbenchHeaderProps, "title"> & {
  readonly fallbackTitle?: string;
}) {
  const title = useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (item) => item.id === state.threads.mainThreadId,
      )?.title ??
      fallbackTitle ??
      "新对话",
  );

  return (
    <WorkbenchHeaderContent
      artifactPaneOpen={artifactPaneOpen}
      onArtifactPaneOpenChange={onArtifactPaneOpenChange}
      title={title}
    />
  );
}

function WorkbenchHeaderContent({
  artifactPaneOpen,
  onArtifactPaneOpenChange,
  title = "新对话",
}: WorkbenchHeaderProps) {
  return (
    <header className="flex h-12 shrink-0 items-center border-b border-border-subtle px-4">
      <h1 className="min-w-0 truncate text-sm font-medium">{title}</h1>
      <Button
        aria-label={artifactPaneOpen ? "收起产物区域" : "打开产物区域"}
        aria-pressed={artifactPaneOpen}
        className="ml-auto"
        onClick={() => onArtifactPaneOpenChange(!artifactPaneOpen)}
        size="icon-sm"
        variant="ghost"
      >
        {artifactPaneOpen ? (
          <PanelRightClose aria-hidden="true" />
        ) : (
          <PanelRightOpen aria-hidden="true" />
        )}
      </Button>
    </header>
  );
}
