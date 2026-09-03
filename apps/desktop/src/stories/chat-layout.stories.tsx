import type { Meta, StoryObj } from "@storybook/nextjs";

import { ArtifactEmpty } from "@/components/chat/artifact/artifact-empty";
import { ArtifactHeader } from "@/components/chat/artifact/artifact-header";
import { ConversationHeader } from "@/components/chat/conversation/conversation-header";
import { PrimarySidebar } from "@/components/app/primary-sidebar";
import { TitleBar, type TitleBarProps } from "@/components/app/title-bar";
import type { WindowControls } from "@/components/app/window-controls";
import { ThemeProvider } from "@/components/theme-provider";
import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";

type ChatLayoutStoryArgs = {
  theme: "light" | "dark";
};

const storyWindowControls: WindowControls = {
  close: async () => undefined,
  isMaximized: async () => false,
  minimize: async () => undefined,
  subscribeMaximized: () => () => undefined,
  toggleMaximize: async () => false,
};

const meta: Meta<ChatLayoutStoryArgs> = {
  title: "Desktop/Chat Layout",
  parameters: {
    layout: "fullscreen",
  },
  argTypes: {
    theme: {
      control: "inline-radio",
      options: ["light", "dark"],
    },
  },
  args: {
    theme: "light",
  },
};

export default meta;

type Story = StoryObj<ChatLayoutStoryArgs>;

function DesktopChatComposition({ theme }: ChatLayoutStoryArgs) {
  const titleBarProps: TitleBarProps = { controls: storyWindowControls };

  return (
    <ThemeProvider
      attribute="class"
      defaultTheme={theme}
      disableTransitionOnChange
      enableSystem={false}
    >
      <div
        className={`${theme} flex h-screen min-h-0 flex-col overflow-hidden`}
      >
        <TitleBar {...titleBarProps} />
        <SidebarProvider className="min-h-0 flex-1">
          <PrimarySidebar />
          <SidebarInset aria-label="应用内容" className="min-h-0 min-w-0">
            <ResizablePanelGroup className="h-full" orientation="horizontal">
              <ResizablePanel defaultSize={70} minSize={40}>
                <section
                  aria-label="对话区域"
                  className="flex h-full min-h-0 flex-col"
                >
                  <ConversationHeader />
                  <div className="flex min-h-0 flex-1 items-center justify-center p-8 text-center text-sm text-muted-foreground">
                    运行时将在这里提供对话界面。
                  </div>
                </section>
              </ResizablePanel>
              <ResizableHandle aria-label="调整对话与产物区域宽度" withHandle />
              <ResizablePanel defaultSize={30} minSize={20}>
                <aside
                  aria-label="产物区域"
                  className="flex h-full min-h-0 flex-col"
                >
                  <ArtifactHeader />
                  <div className="min-h-0 flex-1">
                    <ArtifactEmpty />
                  </div>
                </aside>
              </ResizablePanel>
            </ResizablePanelGroup>
          </SidebarInset>
        </SidebarProvider>
      </div>
    </ThemeProvider>
  );
}

export const Light: Story = {
  args: { theme: "light" },
  render: DesktopChatComposition,
};

export const Dark: Story = {
  args: { theme: "dark" },
  render: DesktopChatComposition,
};
