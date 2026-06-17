import type { ReactNode } from "react";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react", () => ({
  ThreadListPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <aside aria-label="会话侧边栏">{children}</aside>,
    New: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Items: ({ children }: { children: () => ReactNode }) => <>{children()}</>,
  },
  ThreadListItemPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    Trigger: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Title: () => <span>新聊天</span>,
    Archive: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Delete: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
}));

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
