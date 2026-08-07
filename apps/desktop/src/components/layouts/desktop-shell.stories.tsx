import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, type PropsWithChildren } from "react";

import { ThemeProvider } from "@/app/providers/theme-provider";
import { AuxiliaryPaneLayout } from "@/components/layouts/auxiliary-pane-layout";
import { BottomDockLayout } from "@/components/layouts/bottom-dock-layout";
import { DesktopShell } from "@/components/layouts/desktop-shell";
import { PrimarySidebarLayout } from "@/components/layouts/primary-sidebar-layout";
import { TitleBar } from "@/components/layouts/title-bar";
import { WorkbenchLayout } from "@/components/layouts/workbench-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useThemeStore } from "@/stores/theme-store";

function ThemeStory({
  theme,
  children,
}: PropsWithChildren<{ readonly theme: "light" | "dark" }>) {
  const setPreference = useThemeStore((state) => state.setPreference);

  useEffect(() => {
    setPreference(theme);
    return () => setPreference("system");
  }, [setPreference, theme]);

  return <ThemeProvider>{children}</ThemeProvider>;
}

const meta = {
  title: "Desktop/Layout/DesktopShell",
  component: DesktopShell,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof DesktopShell>;

export default meta;
type Story = StoryObj<typeof meta>;

function SidebarExample() {
  return (
    <div className="flex h-full flex-col gap-4 p-3 text-sm">
      <Button variant="secondary" className="justify-start">
        New task
      </Button>
      <nav aria-label="Example navigation" className="grid gap-1">
        <Button variant="ghost" className="justify-start">
          History
        </Button>
        <Button variant="ghost" className="justify-start">
          Projects
        </Button>
        <Button variant="ghost" className="justify-start">
          Settings
        </Button>
      </nav>
    </div>
  );
}

function ShellExample() {
  return (
    <DesktopShell
      titleBar={<TitleBar />}
      sidebar={
        <PrimarySidebarLayout>
          <SidebarExample />
        </PrimarySidebarLayout>
      }
    >
      <WorkbenchLayout
        header={
          <div className="flex h-10 items-center justify-between px-4 text-sm">
            <span>Workspace</span>
            <Button size="sm" variant="ghost">
              Run
            </Button>
          </div>
        }
        main={
          <div className="flex h-full items-center justify-center p-8">
            <div className="w-full max-w-2xl rounded-xl border border-border-default bg-surface-panel p-8 shadow-sm">
              <p className="text-sm text-content-muted">Main workbench</p>
              <h1 className="mt-2 text-2xl font-semibold">Agent workspace</h1>
              <p className="mt-3 text-sm text-content-secondary">
                The feature page owns this content; the shell only owns space.
              </p>
            </div>
          </div>
        }
        auxiliaryPane={
          <AuxiliaryPaneLayout
            title="Inspector"
            toolbar={<Button size="icon-sm" variant="ghost">•••</Button>}
          >
            <div className="grid gap-3 p-4 text-sm">
              <p className="text-content-muted">Auxiliary pane</p>
              <p>One optional right-side surface, like Codex or Claude.</p>
            </div>
          </AuxiliaryPaneLayout>
        }
        bottomDock={
          <BottomDockLayout>
            <Input aria-label="Composer example" placeholder="Ask OpenDesign" />
          </BottomDockLayout>
        }
      />
    </DesktopShell>
  );
}

export const Light: Story = {
  args: { children: null },
  render: () => (
    <ThemeStory theme="light">
      <ShellExample />
    </ThemeStory>
  ),
};

export const Dark: Story = {
  args: { children: null },
  render: () => (
    <ThemeStory theme="dark">
      <ShellExample />
    </ThemeStory>
  ),
};
