import type { Meta, StoryObj } from "@storybook/react-vite";

import { ThreadList } from "@/components/assistant-ui/thread-list";
import {
  TestRuntimeProvider,
  type TestThread,
} from "@/testing/render-with-runtime";

const taskThreads: TestThread[] = [
  {
    status: "regular",
    remoteId: "regular-task",
    externalId: "regular-task",
    title: "钢结构平台设计",
  },
  {
    status: "archived",
    remoteId: "archived-task",
    externalId: "archived-task",
    title: "历史荷载组合校核",
  },
];

const meta = {
  component: ThreadList,
  decorators: [
    (Story) => (
      <TestRuntimeProvider threads={taskThreads}>
        <div className="h-[42rem] w-72 border">
          <Story />
        </div>
      </TestRuntimeProvider>
    ),
  ],
} satisfies Meta<typeof ThreadList>;

export default meta;

type Story = StoryObj<typeof meta>;

export const Catalog: Story = {};
