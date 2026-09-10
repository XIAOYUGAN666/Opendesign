import { act, renderHook } from "@testing-library/react";

import {
  ProjectSelectionProvider,
  useProjectSelection,
} from "@/hooks/use-project-selection";
import { createProjectSelectionStore } from "@/lib/projects/project-selection-store";

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      threadListItem: {
        id: "local-thread",
        remoteId: undefined,
        custom: undefined,
      },
    }),
}));

const selection = {
  projectId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
};

describe("useProjectSelection", () => {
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
});
