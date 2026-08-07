import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, type PropsWithChildren } from "react";

import { Button } from "@/components/ui/button";
import { ThemeProvider } from "@/app/providers/theme-provider";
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
  title: "Design System/Button",
  component: Button,
  parameters: { layout: "centered" },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

function ButtonStates() {
  return (
    <div className="grid min-w-96 gap-6 rounded-xl bg-surface-canvas p-6 text-content-primary">
      <div className="flex flex-wrap items-center gap-2">
        <Button>Primary</Button>
        <Button variant="secondary">Secondary</Button>
        <Button variant="outline">Outline</Button>
        <Button variant="ghost">Ghost</Button>
        <Button variant="destructive">Destructive</Button>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm">Small</Button>
        <Button>Default</Button>
        <Button size="lg">Large</Button>
        <Button disabled>Disabled</Button>
      </div>
      <Button autoFocus>Focus-visible ready</Button>
    </div>
  );
}

export const Light: Story = {
  render: () => (
    <ThemeStory theme="light">
      <ButtonStates />
    </ThemeStory>
  ),
};

export const Dark: Story = {
  render: () => (
    <ThemeStory theme="dark">
      <ButtonStates />
    </ThemeStory>
  ),
};
