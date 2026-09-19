import { act, renderHook } from "@testing-library/react";

import {
  ProjectSelectionProvider,
  useProjectSelection,
} from "@/hooks/use-project-selection";
import { createProjectSelectionStore } from "@/lib/projects/project-selection-store";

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
  projectId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
};

describe("useProjectSelection", () => {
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
    const store = createProjectSelectionStore();
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <ProjectSelectionProvider
        store={store}
        selectableProjectIds={new Set([selection.projectId])}
      >
        {children}
      </ProjectSelectionProvider>
    );
    const { result } = renderHook(() => useProjectSelection(), { wrapper });
    expect(result.current.selection).toBeNull();
    act(() => result.current.selectProject(selection));
    expect(result.current.selection).toEqual(selection);
  });

  test("resolves active thread and binds remote project using threads.mainThreadId when threadListItem is missing", () => {
    mockAuiState = {
      threadListItem: undefined,
      threads: {
        mainThreadId: "thread-active",
        threadItems: [
          {
            id: "thread-active",
            remoteId: "thread-remote-active",
            custom: {
              projectId: selection.projectId,
              workspaceBindingVersion: selection.workspaceBindingVersion,
            },
          },
        ],
      },
    };

    const store = createProjectSelectionStore();
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <ProjectSelectionProvider
        store={store}
        selectableProjectIds={new Set([selection.projectId])}
      >
        {children}
      </ProjectSelectionProvider>
    );
    const { result } = renderHook(() => useProjectSelection(), { wrapper });
    expect(result.current.localThreadId).toBe("thread-active");
    expect(result.current.selection).toEqual(selection);
  });
});
