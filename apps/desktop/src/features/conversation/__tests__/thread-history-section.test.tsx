import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { ConversationAvailabilityContext } from "@/features/conversation/runtime/conversation-availability";
import { ThreadHistorySection } from "@/features/conversation/ui/thread-history-section";
import { TestRuntimeProvider } from "@/testing/render-with-runtime";

describe("ThreadHistorySection", () => {
  test("renders one flat active history navigation without future actions", async () => {
    const user = userEvent.setup();
    render(
      <TestRuntimeProvider
        threads={[
          {
            remoteId: "thread-1",
            externalId: "thread-1",
            title: "结构设计",
            status: "regular",
            lastMessageAt: new Date("2026-08-30T00:00:00Z"),
          },
        ]}
      >
        <ConversationAvailabilityContext value={{ status: "ready" }}>
          <ThreadHistorySection />
        </ConversationAvailabilityContext>
      </TestRuntimeProvider>,
    );

    expect(screen.getByRole("navigation", { name: "对话历史" })).toBeVisible();
    await waitFor(() => expect(screen.getByText("结构设计")).toBeVisible());
    await user.click(screen.getByText("结构设计"));
    expect(
      screen.getByText("结构设计").closest("[aria-current]"),
    ).toHaveAttribute("aria-current", "true");
    expect(screen.queryByText("已归档")).toBeNull();
    expect(screen.queryByRole("button", { name: "删除" })).toBeNull();
    expect(screen.queryByRole("button", { name: "搜索" })).toBeNull();
  });
});
