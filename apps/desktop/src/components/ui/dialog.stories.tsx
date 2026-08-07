import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, type PropsWithChildren } from "react";

import { ThemeProvider } from "@/app/providers/theme-provider";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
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
  title: "Design System/Dialog",
  component: Dialog,
  parameters: { layout: "centered" },
} satisfies Meta<typeof Dialog>;

export default meta;
type Story = StoryObj<typeof meta>;

function DialogStates() {
  return (
    <div className="rounded-xl bg-surface-canvas p-6 text-content-primary">
      <Dialog defaultOpen>
        <DialogTrigger render={<Button variant="outline" />}>
          Open dialog
        </DialogTrigger>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Review changes</DialogTitle>
            <DialogDescription>
              Confirm the next action before continuing.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline">Cancel</Button>
            <Button variant="destructive">Delete</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export const Light: Story = {
  render: () => (
    <ThemeStory theme="light">
      <DialogStates />
    </ThemeStory>
  ),
};

export const Dark: Story = {
  render: () => (
    <ThemeStory theme="dark">
      <DialogStates />
    </ThemeStory>
  ),
};
