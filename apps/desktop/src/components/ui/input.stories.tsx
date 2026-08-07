import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, type PropsWithChildren } from "react";

import { ThemeProvider } from "@/app/providers/theme-provider";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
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
  title: "Design System/Input",
  component: Input,
  parameters: { layout: "centered" },
} satisfies Meta<typeof Input>;

export default meta;
type Story = StoryObj<typeof meta>;

function InputStates() {
  return (
    <div className="grid w-[28rem] gap-4 rounded-xl bg-surface-canvas p-6 text-content-primary">
      <label className="grid gap-2 text-sm">
        Default
        <Input placeholder="Write a message" />
      </label>
      <label className="grid gap-2 text-sm">
        Focus-visible ready
        <Input autoFocus defaultValue="Focus state" />
      </label>
      <label className="grid gap-2 text-sm">
        Error
        <Input aria-invalid="true" defaultValue="Invalid value" />
      </label>
      <label className="grid gap-2 text-sm">
        Disabled
        <Input disabled defaultValue="Unavailable" />
      </label>
      <label className="grid gap-2 text-sm">
        Multiline
        <Textarea placeholder="Add context" />
      </label>
    </div>
  );
}

export const Light: Story = {
  render: () => (
    <ThemeStory theme="light">
      <InputStates />
    </ThemeStory>
  ),
};

export const Dark: Story = {
  render: () => (
    <ThemeStory theme="dark">
      <InputStates />
    </ThemeStory>
  ),
};
