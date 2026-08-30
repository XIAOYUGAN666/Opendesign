import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { ConversationSurface } from "@/features/conversation/ui/conversation-surface";
import { NewConversationButton } from "@/features/conversation/ui/new-conversation-button";
import { ConversationAvailabilityContext } from "@/features/conversation/runtime/conversation-availability";
import { TestSingleThreadRuntimeProvider } from "@/testing/render-with-runtime";

describe("Workbench conversation product scope", () => {
  test("renders the compact MVP surface and omits future actions", () => {
    render(
      <TestSingleThreadRuntimeProvider>
        <ConversationAvailabilityContext value={{ status: "ready" }}>
          <ConversationSurface />
        </ConversationAvailabilityContext>
      </TestSingleThreadRuntimeProvider>,
    );

    expect(screen.getByRole("region", { name: "当前对话" })).toBeVisible();
    expect(screen.getByRole("textbox", { name: "发送消息" })).toBeEnabled();
    expect(
      screen.getByRole("heading", { name: "我们要做什么？" }),
    ).toBeVisible();

    for (const name of [
      "添加附件",
      "语音输入",
      "选择模型",
      "编辑消息",
      "重新生成",
      "归档",
      "删除",
      "搜索对话",
    ]) {
      expect(screen.queryByRole("button", { name })).toBeNull();
    }
  });

  test("new conversation delegates to assistant-ui thread switching", async () => {
    const user = userEvent.setup();
    render(
      <TestSingleThreadRuntimeProvider>
        <ConversationAvailabilityContext value={{ status: "ready" }}>
          <NewConversationButton />
        </ConversationAvailabilityContext>
      </TestSingleThreadRuntimeProvider>,
    );

    expect(screen.getByRole("button", { name: "新对话" })).toBeEnabled();
    await user.click(screen.getByRole("button", { name: "新对话" }));
  });

  test("unavailable new conversation is disabled without a runtime hook", () => {
    render(<NewConversationButton disabled />);
    expect(screen.getByRole("button", { name: "新对话" })).toBeDisabled();
  });

  test("disables the composer when an unsupported message part is present", () => {
    render(
      <TestSingleThreadRuntimeProvider
        initialMessages={[
          {
            role: "assistant",
            content: [{ type: "reasoning", text: "内部状态" }],
          },
        ]}
      >
        <ConversationAvailabilityContext value={{ status: "ready" }}>
          <ConversationSurface />
        </ConversationAvailabilityContext>
      </TestSingleThreadRuntimeProvider>,
    );

    expect(screen.getByText("暂不支持此消息内容")).toBeVisible();
    expect(screen.getByRole("textbox", { name: "发送消息" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "发送" })).toBeDisabled();
  });
});

describe("conversation failure", () => {
  test("exports a stable safe failure taxonomy", async () => {
    const { classifyConversationFailure } =
      await import("@/features/conversation/runtime/conversation-error");
    expect(classifyConversationFailure(new Error("secret"))).toEqual({
      category: "runFailed",
      retryable: true,
    });
    expect(classifyConversationFailure(undefined)).toBeUndefined();
  });
});
