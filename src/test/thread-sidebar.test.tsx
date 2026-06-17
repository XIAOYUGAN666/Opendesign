import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ThreadSidebar } from "../features/chat/ui/ThreadSidebar";

describe("assistant-ui thread sidebar", () => {
  it("renders the base demo style conversation sidebar", () => {
    render(<ThreadSidebar />);

    const sidebar = screen.getByLabelText("会话侧边栏");
    expect(within(sidebar).getByText("助理UI用户界面")).toBeInTheDocument();
    expect(within(sidebar).getByRole("button", { name: "新讨论串" })).toBeInTheDocument();
    expect(within(sidebar).getByRole("navigation", { name: "会话列表" })).toBeInTheDocument();
  });
});
