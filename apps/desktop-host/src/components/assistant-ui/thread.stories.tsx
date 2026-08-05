import type { Meta, StoryObj } from "@storybook/react-vite";
import type { ThreadMessageLike } from "@assistant-ui/react";

import { Thread } from "@/components/assistant-ui/thread";
import { TestSingleThreadRuntimeProvider } from "@/testing/render-with-runtime";

const markdownMessages: ThreadMessageLike[] = [
  {
    role: "assistant",
    content: [
      {
        type: "text",
        text: "## 初步计算\n\n- 截面已满足强度要求\n- 建议复核连接节点\n\n```text\nN = 125 kN\n```",
      },
    ],
    status: { type: "complete", reason: "stop" },
  },
];

const meta = {
  component: Thread,
  decorators: [
    (Story, context) => (
      <TestSingleThreadRuntimeProvider
        initialMessages={context.parameters.initialMessages}
      >
        <div className="h-[42rem] w-[48rem] border">
          <Story />
        </div>
      </TestSingleThreadRuntimeProvider>
    ),
  ],
} satisfies Meta<typeof Thread>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Empty: Story = {};

export const MarkdownResponse: Story = {
  parameters: { initialMessages: markdownMessages },
};
