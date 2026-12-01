import { act, renderHook, waitFor } from "@testing-library/react";
import {
  useEndTaskRecovery,
  type EndTaskRecoveryOptions,
} from "@/features/chat/hooks/use-end-task-recovery";
import type { EndTaskState } from "@/features/plugins/agent-client";

const idle = (threadId: string): EndTaskState => ({
  threadId,
  result: null,
  continuation: null,
});
function options(
  readEndTask = jest.fn().mockResolvedValue(idle("remote-a")),
): EndTaskRecoveryOptions {
  return {
    threadId: "local-a",
    remoteId: "remote-a",
    taskRuntime: { readEndTask, endTask: jest.fn(), refresh: jest.fn() },
    revision: 0,
    enabled: true,
  };
}
it("reads as soon as remote identity exists and forwards a cancellable read signal", async () => {
  const props = options();
  const { result, unmount } = renderHook(() => useEndTaskRecovery(props));
  expect(result.current.state).toBe("loading");
  await waitFor(() => expect(result.current.state).toEqual(idle("remote-a")));
  expect(props.taskRuntime!.readEndTask).toHaveBeenCalledWith(
    "remote-a",
    expect.any(AbortSignal),
  );
  const signal = jest.mocked(props.taskRuntime!.readEndTask!).mock
    .calls[0]![1]!;
  unmount();
  expect(signal.aborted).toBe(true);
  expect(props.taskRuntime!.endTask).not.toHaveBeenCalled();
});
it("aborts stale navigation reads and ignores their delayed result", async () => {
  let resolve!: (value: EndTaskState) => void;
  const read = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise<EndTaskState>((done) => {
          resolve = done;
        }),
    )
    .mockResolvedValue(idle("remote-b"));
  const props = options(read);
  const { result, rerender } = renderHook(useEndTaskRecovery, {
    initialProps: props,
  });
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  const oldSignal = read.mock.calls[0]![1] as AbortSignal;
  rerender({ ...props, threadId: "local-b", remoteId: "remote-b" });
  await waitFor(() => expect(result.current.state).toEqual(idle("remote-b")));
  expect(oldSignal.aborted).toBe(true);
  await act(async () => resolve(idle("remote-a")));
  expect(result.current.state).toEqual(idle("remote-b"));
});
it("retries failed reads by revision and fails closed on a mismatched remote identity", async () => {
  const read = jest
    .fn()
    .mockRejectedValueOnce(new Error("private"))
    .mockResolvedValueOnce(idle("different-thread"))
    .mockResolvedValue(idle("remote-a"));
  const props = options(read);
  const { result, rerender } = renderHook(useEndTaskRecovery, {
    initialProps: props,
  });
  await waitFor(() => expect(result.current.state).toBe("failed"));
  rerender({ ...props, revision: 1 });
  await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(result.current.state).toBe("failed"));
  rerender({ ...props, revision: 2 });
  await waitFor(() => expect(result.current.state).toEqual(idle("remote-a")));
});
it("confirms only the exact recovered end request after authoritative refresh", async () => {
  const state: EndTaskState = {
    threadId: "remote-a",
    result: { threadId: "remote-a", requestId: "request-1", status: "ending" },
    continuation: {
      threadId: "remote-a",
      requestId: "request-1",
      checkpointId: "cp",
      interruptIds: ["interrupt"],
    },
  };
  const props = options(jest.fn().mockResolvedValue(state));
  const { result } = renderHook(() => useEndTaskRecovery(props));
  await waitFor(() => expect(result.current.state).toEqual(state));
  act(() => result.current.confirmEnded("different-request"));
  expect(result.current.state).toEqual(state);
  act(() => result.current.confirmEnded("request-1"));
  expect(result.current.state).toEqual({
    ...state,
    result: { ...state.result, status: "ended" },
    continuation: null,
  });
  expect(props.taskRuntime!.endTask).not.toHaveBeenCalled();
});
