import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  type ChatModelAdapter,
  type ThreadMessageLike,
  useAui,
  useLocalRuntime,
} from "@assistant-ui/react";
import type { FC } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Thread } from "@/components/assistant-ui/thread";

const initialMessages: ThreadMessageLike[] = [
  {
    id: "u1",
    role: "user",
    content: [{ type: "text", text: "用户问题" }],
  },
  {
    id: "a1",
    role: "assistant",
    content: [{ type: "text", text: "助手回答" }],
    status: { type: "complete", reason: "stop" },
  },
];

const immediateAdapter: ChatModelAdapter = {
  async *run() {
    yield {
      content: [{ type: "text", text: "重新生成回答" }],
    };
  },
};

let capturedAui: ReturnType<typeof useAui> | undefined;

const CaptureAui: FC = () => {
  capturedAui = useAui();
  return null;
};

const renderThread = (
  adapter: ChatModelAdapter = immediateAdapter,
  messages: ThreadMessageLike[] = initialMessages,
) => {
  capturedAui = undefined;
  const App: FC = () => {
    const runtime = useLocalRuntime(adapter, { initialMessages: messages });
    return (
      <AssistantRuntimeProvider runtime={runtime}>
        <CaptureAui />
        <Thread />
      </AssistantRuntimeProvider>
    );
  };
  const view = render(<App />);
  return waitFor(() => {
    expect(capturedAui?.thread().getState().messages).toHaveLength(
      messages.length,
    );
  }).then(() => ({ ...view, aui: () => capturedAui! }));
};

const messageRoot = (
  container: HTMLElement,
  role: "user" | "assistant",
) => {
  const root = container.querySelector<HTMLElement>(`[data-role="${role}"]`);
  expect(root).not.toBeNull();
  return root!;
};

const hoverUserMessage = async (container: HTMLElement) => {
  const root = messageRoot(container, "user");
  fireEvent.mouseEnter(root);
  await waitFor(() => {
    expect(root.querySelector(".aui-user-action-bar-root")).not.toBeNull();
  });
  return root;
};

const expectBefore = (first: Element, second: Element) => {
  expect(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).not.toBe(0);
};

const readBlob = (blob: Blob) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result ?? "")));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(blob);
  });

beforeEach(() => {
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText: vi.fn(async () => {}) },
  });
  Object.defineProperty(URL, "createObjectURL", {
    configurable: true,
    value: vi.fn(() => "blob:assistant-message"),
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    configurable: true,
    value: vi.fn(),
  });
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("message action bars", () => {
  it("renders direct role-specific actions and uses the official floating state", async () => {
    const { container } = await renderThread();
    const assistant = messageRoot(container, "assistant");
    const assistantBar = assistant.querySelector<HTMLElement>(
      ".aui-assistant-action-bar-root",
    );

    expect(assistantBar).not.toBeNull();
    expect(assistantBar).not.toHaveAttribute("data-floating");
    expect(container.querySelector(".aui-branch-picker-root")).toBeNull();
    const assistantButtons = within(assistantBar!).getAllByRole("button");
    expect(
      assistantButtons.map((button) => button.textContent?.trim()),
    ).toEqual(["复制", "重新生成", "导出 Markdown"]);
    for (const button of assistantButtons) expect(button).toHaveClass("size-7");
    expect(screen.queryByRole("button", { name: "更多" })).not.toBeInTheDocument();

    const user = await hoverUserMessage(container);
    const userBar = user.querySelector<HTMLElement>(".aui-user-action-bar-root");
    expect(userBar).toHaveAttribute("data-floating", "true");
    expect(userBar).toHaveClass(
      "motion-reduce:data-[floating]:animate-none",
    );
    const userButtons = within(userBar!).getAllByRole("button");
    expect(
      userButtons.map((button) => button.textContent?.trim()),
    ).toEqual(["复制", "编辑"]);
    for (const button of userButtons) expect(button).toHaveClass("size-7");

    fireEvent.mouseLeave(user);
    await waitFor(() => {
      expect(user.querySelector(".aui-user-action-bar-root")).toBeNull();
    });
  });

  it("reserves the full user action bar frame before hover", async () => {
    const { container } = await renderThread();
    const user = messageRoot(container, "user");
    const footer = user.querySelector<HTMLElement>(
      '[data-slot="aui_user-message-footer"]',
    );

    expect(footer).toHaveClass("min-h-[34px]");
    expect(user.querySelector(".aui-user-action-bar-root")).toBeNull();

    await hoverUserMessage(container);

    expect(
      user.querySelector(".aui-user-action-bar-root"),
    ).toHaveAttribute("data-floating", "true");
  });

  it("copies both user and assistant text and clears copied state after two seconds", async () => {
    const { container } = await renderThread();
    const user = await hoverUserMessage(container);
    vi.useFakeTimers();
    const userCopy = within(user).getByRole("button", { name: "复制" });
    const assistantCopy = within(messageRoot(container, "assistant")).getByRole(
      "button",
      { name: "复制" },
    );
    const writeText = vi.mocked(navigator.clipboard.writeText);

    await act(async () => {
      fireEvent.click(userCopy);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(writeText).toHaveBeenCalledWith("用户问题");
    expect(userCopy).toHaveAttribute("data-copied", "true");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(userCopy).not.toHaveAttribute("data-copied");

    await act(async () => {
      fireEvent.click(assistantCopy);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(writeText).toHaveBeenLastCalledWith("助手回答");
    expect(assistantCopy).toHaveAttribute("data-copied", "true");
  });

  it("exports assistant text through the default Markdown download", async () => {
    const { container } = await renderThread();
    const exportButton = within(messageRoot(container, "assistant")).getByRole(
      "button",
      { name: "导出 Markdown" },
    );

    fireEvent.click(exportButton);

    const createObjectURL = vi.mocked(URL.createObjectURL);
    expect(createObjectURL).toHaveBeenCalledOnce();
    const blob = createObjectURL.mock.calls[0]![0] as Blob;
    expect(blob.type).toBe("text/markdown");
    expect(await readBlob(blob)).toBe("助手回答");
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalledOnce();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:assistant-message");
  });

  it("lets official primitives disable copy and export when text is empty", async () => {
    const { container } = await renderThread(immediateAdapter, [
      {
        id: "a-empty",
        role: "assistant",
        content: [],
        status: { type: "complete", reason: "stop" },
      },
    ]);
    const assistant = messageRoot(container, "assistant");

    expect(
      within(assistant).getByRole("button", { name: "复制" }),
    ).toBeDisabled();
    expect(
      within(assistant).getByRole("button", { name: "导出 Markdown" }),
    ).toBeDisabled();
  });

  it("enters and cancels the official user EditComposer", async () => {
    const { container } = await renderThread();
    const user = await hoverUserMessage(container);

    fireEvent.click(within(user).getByRole("button", { name: "编辑" }));

    const editComposer = await waitFor(() => {
      const root = container.querySelector<HTMLElement>(
        ".aui-edit-composer-root",
      );
      expect(root).not.toBeNull();
      return root!;
    });
    const editor = within(editComposer).getByRole("textbox");
    expect(editor).toHaveValue("用户问题");
    fireEvent.click(screen.getByRole("button", { name: "取消" }));

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "取消" })).not.toBeInTheDocument();
      expect(messageRoot(container, "user")).toBeInTheDocument();
    });
  });

  it("creates a real assistant branch and keeps ActionBar before BranchPicker", async () => {
    const { container } = await renderThread();

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));

    await waitFor(() => {
      const assistant = messageRoot(container, "assistant");
      expect(
        assistant.querySelector(".aui-branch-picker-state"),
      ).toHaveTextContent(/2\s*\/\s*2/);
    });

    const footer = container.querySelector<HTMLElement>(
      '[data-slot="aui_assistant-message-footer"]',
    )!;
    const actionSlot = footer.querySelector<HTMLElement>(
      '[data-slot="aui_assistant-action-bar-slot"]',
    )!;
    const picker = footer.querySelector<HTMLElement>(
      ".aui-branch-picker-root",
    )!;
    expect(actionSlot).toHaveClass("w-24");
    expectBefore(actionSlot, picker);
  });

  it("creates a real user edit branch and keeps Copy, Edit, BranchPicker order", async () => {
    const { container } = await renderThread();
    const user = await hoverUserMessage(container);

    fireEvent.click(within(user).getByRole("button", { name: "编辑" }));
    const editComposer = await waitFor(() => {
      const root = container.querySelector<HTMLElement>(
        ".aui-edit-composer-root",
      );
      expect(root).not.toBeNull();
      return root!;
    });
    const editor = within(editComposer).getByRole("textbox");
    fireEvent.change(editor, { target: { value: "已编辑问题" } });
    fireEvent.click(screen.getByRole("button", { name: "更新" }));

    await waitFor(() => {
      expect(
        messageRoot(container, "user").querySelector(
          ".aui-branch-picker-state",
        ),
      ).toHaveTextContent(/2\s*\/\s*2/);
    });

    const editedUser = await hoverUserMessage(container);
    const footer = editedUser.querySelector<HTMLElement>(
      '[data-slot="aui_user-message-footer"]',
    )!;
    const actionSlot = footer.querySelector<HTMLElement>(
      '[data-slot="aui_user-action-bar-slot"]',
    )!;
    const picker = footer.querySelector<HTMLElement>(
      ".aui-branch-picker-root",
    )!;
    expect(actionSlot).toHaveClass("w-16");
    expectBefore(actionSlot, picker);
    expect(
      within(actionSlot).getAllByRole("button").map((button) =>
        button.textContent?.trim(),
      ),
    ).toEqual(["复制", "编辑"]);
  });

  it("hides ActionBars while running while BranchPicker follows runtime availability", async () => {
    let runCount = 0;
    let releaseSecondRun: (() => void) | undefined;
    const adapter: ChatModelAdapter = {
      async *run() {
        runCount += 1;
        if (runCount === 2) {
          await new Promise<void>((resolve) => {
            releaseSecondRun = resolve;
          });
        }
        yield {
          content: [{ type: "text", text: `回答 ${runCount}` }],
        };
      },
    };
    const { container, aui } = await renderThread(adapter);

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));
    await waitFor(() => {
      expect(
        messageRoot(container, "assistant").querySelector(
          ".aui-branch-picker-root",
        ),
      ).not.toBeNull();
    });

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));
    await waitFor(() => {
      expect(aui().thread().getState().isRunning).toBe(true);
      expect(container.querySelector(".aui-assistant-action-bar-root")).toBeNull();
      expect(container.querySelector(".aui-user-action-bar-root")).toBeNull();
    });

    const assistant = messageRoot(container, "assistant");
    expect(aui().thread().getState().capabilities.switchBranchDuringRun).toBe(
      true,
    );
    expect(
      within(assistant).getByRole("button", { name: "上一个" }),
    ).toBeEnabled();

    act(() => {
      releaseSecondRun?.();
    });
    await waitFor(() => {
      expect(aui().thread().getState().isRunning).toBe(false);
      expect(
        within(messageRoot(container, "assistant")).getByRole("button", {
          name: "上一个",
        }),
      ).toBeEnabled();
    });
  });
});
