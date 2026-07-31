import { render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ActiveThreadRuntimeLifecycle } from "@/assistant/ActiveThreadRuntimeLifecycle";

const mocks = vi.hoisted(() => {
  const statuses = new Map<string, "archived" | "new" | "regular">();
  const detachById = new Map<string, ReturnType<typeof vi.fn>>();

  const threads = {
    getState: vi.fn(() => ({ mainThreadId: "thread-a" })),
    item: vi.fn(({ id }: { id: string }) => {
      const detach = detachById.get(id) ?? vi.fn();
      detachById.set(id, detach);

      return {
        detach,
        getState: () => ({ id, status: statuses.get(id) ?? "regular" }),
      };
    }),
  };

  return {
    activeThreadId: "thread-a",
    detachById,
    statuses,
    threads,
  };
});

vi.mock("@assistant-ui/react", () => ({
  useAui: () => ({ threads: () => mocks.threads }),
  useAuiState: (selector: (state: { threads: { mainThreadId: string } }) => unknown) =>
    selector({ threads: { mainThreadId: mocks.activeThreadId } }),
}));

describe("ActiveThreadRuntimeLifecycle", () => {
  beforeEach(() => {
    mocks.activeThreadId = "thread-a";
    mocks.detachById.clear();
    mocks.statuses.clear();
    mocks.threads.getState.mockImplementation(() => ({ mainThreadId: mocks.activeThreadId }));
    mocks.threads.item.mockClear();
  });

  it("releases the previously active initialized task after switching tasks", () => {
    mocks.statuses.set("thread-a", "regular");
    const { rerender } = render(<ActiveThreadRuntimeLifecycle />);

    mocks.activeThreadId = "thread-b";
    rerender(<ActiveThreadRuntimeLifecycle />);

    expect(mocks.detachById.get("thread-a")).toHaveBeenCalledTimes(1);
  });

  it("releases a previously active archived task after switching tasks", () => {
    mocks.statuses.set("thread-a", "archived");
    const { rerender } = render(<ActiveThreadRuntimeLifecycle />);

    mocks.activeThreadId = "thread-b";
    rerender(<ActiveThreadRuntimeLifecycle />);

    expect(mocks.detachById.get("thread-a")).toHaveBeenCalledTimes(1);
  });

  it("keeps an uninitialized local task mounted after switching away", () => {
    mocks.statuses.set("thread-a", "new");
    const { rerender } = render(<ActiveThreadRuntimeLifecycle />);

    mocks.activeThreadId = "thread-b";
    rerender(<ActiveThreadRuntimeLifecycle />);

    expect(mocks.detachById.get("thread-a")).not.toHaveBeenCalled();
  });

  it("does not release a task that became current again before cleanup", () => {
    mocks.statuses.set("thread-a", "regular");
    const { rerender } = render(<ActiveThreadRuntimeLifecycle />);

    mocks.activeThreadId = "thread-b";
    mocks.threads.getState.mockReturnValueOnce({ mainThreadId: "thread-a" });
    rerender(<ActiveThreadRuntimeLifecycle />);

    expect(mocks.detachById.get("thread-a")).toBeUndefined();
  });
});
