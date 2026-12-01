import { act, renderHook } from "@testing-library/react";
import {
  SidePanelProvider,
  useSidePanel,
  type PanelOwner,
  type TaskSelection,
} from "@/features/chat/components/sidepanel/sidepanel-context";
let owner: PanelOwner;
const select: TaskSelection = {
  connectionKey: "one",
  threadId: "local",
  ownerMessageId: "message",
  parentTaskIds: [],
  toolCallId: "call",
};
function Wrapper({ children }: { children: React.ReactNode }) {
  return <SidePanelProvider owner={owner}>{children}</SidePanelProvider>;
}
beforeEach(() => {
  window.localStorage.clear();
  owner = { connectionKey: "one", threadId: "local" };
});
test("selection opens the panel; closing preserves selection without backend actions", () => {
  const { result } = renderHook(useSidePanel, { wrapper: Wrapper });
  act(() => result.current.selectTask(select));
  expect(result.current.open).toBe(true);
  act(() => result.current.onOpenChange(false));
  expect(result.current.selection?.toolCallId).toBe("call");
  expect(result.current.open).toBe(false);
});
test("remote alias promotion preserves selection; another connection cannot restore it", () => {
  const { result, rerender } = renderHook(useSidePanel, { wrapper: Wrapper });
  act(() => result.current.selectTask(select));
  owner = { ...owner, remoteId: "remote" };
  rerender();
  expect(result.current.selection?.threadId).toBe("remote");
  expect(result.current.open).toBe(true);
  owner = { ...owner, connectionKey: "two" };
  rerender();
  expect(result.current.selection).toBeNull();
  expect(result.current.open).toBe(false);
});
test("view preferences stay ephemeral and separate by task", () => {
  const { result } = renderHook(useSidePanel, { wrapper: Wrapper });
  act(() =>
    result.current.setViewPreferences("a", {
      scrollTop: 120,
      disclosure: new Map([["run", true]]),
    }),
  );
  expect(result.current.getViewPreferences("a").scrollTop).toBe(120);
  expect(result.current.getViewPreferences("b").scrollTop).toBe(0);
  expect(window.localStorage.length).toBe(0);
});
