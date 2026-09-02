import type { Meta, StoryObj } from "@storybook/nextjs";

import { AppShell } from "@/app/_shell/app-shell";
import type { WindowControls } from "@/app/_shell/window-controls";
import { WorkbenchPage } from "@/app/_workbench/workbench-page";

const storyWindowControls: WindowControls = {
  async minimize() {},
  async toggleMaximize() {
    return false;
  },
  async close() {},
  async isMaximized() {
    return false;
  },
  subscribeMaximized() {
    return () => undefined;
  },
};

type WorkbenchFixtureProps = {
  readonly compactLayout: boolean;
  readonly artifactPaneOpen: boolean;
};

function WorkbenchFixture({
  compactLayout,
  artifactPaneOpen,
}: WorkbenchFixtureProps) {
  return (
    <AppShell windowControls={storyWindowControls}>
      <WorkbenchPage
        chat={
          <div className="grid h-full place-items-center text-sm text-muted-foreground">
            Chat surface is supplied by the runtime in the application.
          </div>
        }
        compactLayout={compactLayout}
        initialArtifactPaneOpen={artifactPaneOpen}
      />
    </AppShell>
  );
}

const meta = {
  title: "Workbench/Shell",
  component: WorkbenchFixture,
  parameters: { layout: "fullscreen" },
  args: {
    compactLayout: false,
    artifactPaneOpen: false,
  },
} satisfies Meta<typeof WorkbenchFixture>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Desktop: Story = {};
export const ArtifactOpen: Story = {
  args: { artifactPaneOpen: true },
};
export const CompactOverlay: Story = {
  args: { compactLayout: true, artifactPaneOpen: true },
};
