import type { Meta, StoryObj } from "@storybook/react-vite";
import { RouterProvider, createMemoryRouter } from "react-router-dom";

import { createAppRoutes } from "@/app/router/app-router";

const meta = {
  title: "Workbench/Route",
  parameters: { layout: "fullscreen" },
} satisfies Meta;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  render: () => (
    <RouterProvider
      router={createMemoryRouter(createAppRoutes(), {
        initialEntries: ["/workbench"],
      })}
    />
  ),
};
