import { act, renderHook } from "@testing-library/react";
import {
  type ComposerSteerTarget,
  useComposerSteer,
} from "@/features/chat/hooks/use-composer-steer";

let mockDraft: string;
let mockRemoteId: string;
const mockSetText = jest.fn();
jest.mock("@assistant-ui/react", () => ({
  useAui: () => ({
    threadListItem: { getState: () => ({ remoteId: mockRemoteId }) },
    thread: {
      composer: () => ({
        getState: () => ({ text: mockDraft, attachments: [] }),
        setText: mockSetText,
      }),
    },
  }),
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({ composer: { text: mockDraft, attachments: [] } }),
}));

function deferred() {
  let accept!: () => void;
  let reject!: (error: unknown) => void;
  const task = new Promise<void>((resolve, fail) => {
    accept = resolve;
    reject = fail;
  });
  return { task, accept, reject };
}

beforeEach(() => {
  mockDraft = "继续当前轮";
  mockRemoteId = "thread-a";
  mockSetText.mockClear();
});

test("coalesces overlapping submissions and clears only the confirmed draft", async () => {
  const response = deferred();
  const send = jest.fn<Promise<void>, [string, string, AbortSignal]>(
    () => response.task,
  );
  const target = { threadId: "thread-a", logicalTurnId: "turn-a", send };
  const { result } = renderHook(() => useComposerSteer(target));
  act(() => {
    result.current.submit();
    result.current.submit();
  });
  expect(send).toHaveBeenCalledTimes(1);
  expect(send).toHaveBeenCalledWith(
    expect.any(String),
    mockDraft,
    expect.any(AbortSignal),
  );
  await act(async () => response.accept());
  expect(mockSetText).toHaveBeenCalledWith("");
});

test("reuses the stable message ID after an unconfirmed response", async () => {
  const response = deferred();
  const send = jest.fn<Promise<void>, [string, string, AbortSignal]>(
    () => response.task,
  );
  const target = { threadId: "thread-a", logicalTurnId: "turn-a", send };
  const { result } = renderHook(() => useComposerSteer(target));
  act(() => result.current.submit());
  await act(async () => response.reject({ category: "agentUnavailable" }));
  expect(mockSetText).not.toHaveBeenCalled();
  expect(result.current.message).toContain("草稿已保留");
  const retry = deferred();
  send.mockReturnValue(retry.task);
  act(() => result.current.submit());
  expect(send.mock.calls.at(1)?.[0]).toBe(send.mock.calls.at(0)?.[0]);
  await act(async () => retry.accept());
  expect(mockSetText).toHaveBeenCalledTimes(1);
});

test("a late receipt cannot clear the draft after changing connections or threads", async () => {
  const response = deferred();
  const send = jest.fn<Promise<void>, [string, string, AbortSignal]>(
    () => response.task,
  );
  const first: ComposerSteerTarget = {
    threadId: "thread-a",
    logicalTurnId: "turn-a",
    send,
  };
  const second: ComposerSteerTarget = {
    threadId: "thread-b",
    logicalTurnId: "turn-b",
    send,
  };
  const { result, rerender } = renderHook(
    ({ target }) => useComposerSteer(target),
    {
      initialProps: { target: first },
    },
  );
  act(() => result.current.submit());
  mockRemoteId = "thread-b";
  rerender({ target: second });
  expect(send.mock.calls[0]?.[2].aborted).toBe(true);
  await act(async () => response.accept());
  expect(mockSetText).not.toHaveBeenCalled();
});
