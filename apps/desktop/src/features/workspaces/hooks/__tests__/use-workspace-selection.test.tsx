import { act, renderHook } from "@testing-library/react";

import {
  WorkspaceSelectionProvider,
  useWorkspaceSelection,
} from "@/features/workspaces/hooks/use-workspace-selection";
import { createWorkspaceSelectionStore } from "@/features/workspaces/workspace-selection-store";

let mockAuiState: Record<string, unknown> = {
  threadListItem: {
    id: "local-thread",
    remoteId: undefined,
    custom: undefined,
  },
};

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector(mockAuiState),
}));

const selection = {
  workspaceId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
};

describe("useWorkspaceSelection", () => {
  beforeEach(() => {
    mockAuiState = {
      threadListItem: {
        id: "local-thread",
        remoteId: undefined,
        custom: undefined,
      },
    };
  });

  test("reads and updates only the active local thread selection", () => {
    const store = createWorkspaceSelectionStore();
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <WorkspaceSelectionProvider
        store={store}
        selectableWorkspaceIds={new Set([selection.workspaceId])}
      >
        {children}
      </WorkspaceSelectionProvider>
    );
    const { result } = renderHook(() => useWorkspaceSelection(), { wrapper });
    expect(result.current.selection).toBeNull();
    act(() => result.current.selectWorkspace(selection));
    expect(result.current.selection).toEqual(selection);
  });

  test("resolves active thread and binds remote workspace using threads.mainThreadId when threadListItem is missing", () => {
    mockAuiState = {
      threadListItem: undefined,
      threads: {
        mainThreadId: "thread-active",
        threadItems: [
          {
            id: "thread-active",
            remoteId: "thread-remote-active",
            custom: {
              workspaceId: selection.workspaceId,
              workspaceBindingVersion: selection.workspaceBindingVersion,
            },
          },
        ],
      },
    };

    const store = createWorkspaceSelectionStore();
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <WorkspaceSelectionProvider
        store={store}
        selectableWorkspaceIds={new Set([selection.workspaceId])}
      >
        {children}
      </WorkspaceSelectionProvider>
    );
    const { result } = renderHook(() => useWorkspaceSelection(), { wrapper });
    expect(result.current.localThreadId).toBe("thread-active");
    expect(result.current.selection).toEqual(selection);
  });
});
