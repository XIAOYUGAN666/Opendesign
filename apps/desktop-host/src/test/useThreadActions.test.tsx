import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  archive: vi.fn(async () => undefined),
  deleteThread: vi.fn(async () => undefined),
  getItemById: vi.fn(),
  switchToNewThread: vi.fn(async () => undefined),
}));

vi.mock("@assistant-ui/react", () => ({
  useAssistantRuntime: () => ({
    threads: {
      getItemById: mocks.getItemById,
      getState: () => ({ mainThreadId: "thread-1" }),
      switchToNewThread: mocks.switchToNewThread,
    },
  }),
}));

import { useThreadActions } from "@/components/assistant-ui/thread-action-dialogs";

function ActionsProbe() {
  const actions = useThreadActions();
  return (
    <>
      <button type="button" onClick={() => void actions.archive("thread-1")}>
        归档当前会话
      </button>
      <button
        type="button"
        onClick={() =>
          void actions.deleteThread({ id: "thread-1", title: "当前会话" })
        }
      >
        删除当前会话
      </button>
    </>
  );
}

describe("useThreadActions", () => {
  beforeEach(() => {
    mocks.archive.mockClear();
    mocks.deleteThread.mockClear();
    mocks.getItemById.mockReset();
    mocks.switchToNewThread.mockClear();
    mocks.getItemById.mockReturnValue({
      archive: mocks.archive,
      delete: mocks.deleteThread,
      getState: () => ({}),
    });
  });

  it("lets the official item runtime switch away when archiving the current item", async () => {
    const user = userEvent.setup();
    render(<ActionsProbe />);

    await user.click(screen.getByRole("button", { name: "归档当前会话" }));

    await waitFor(() => expect(mocks.archive).toHaveBeenCalledOnce());
    expect(mocks.switchToNewThread).not.toHaveBeenCalled();
  });

  it("lets the official item runtime switch away when deleting the current item", async () => {
    const user = userEvent.setup();
    render(<ActionsProbe />);

    await user.click(screen.getByRole("button", { name: "删除当前会话" }));

    await waitFor(() => expect(mocks.deleteThread).toHaveBeenCalledOnce());
    expect(mocks.switchToNewThread).not.toHaveBeenCalled();
  });
});
