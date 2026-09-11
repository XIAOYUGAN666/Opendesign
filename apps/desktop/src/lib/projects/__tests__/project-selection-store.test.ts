import {
  createProjectSelectionStore,
  selectionFromRemoteCustom,
} from "@/lib/projects/project-selection-store";

const first = {
  projectId: "11111111-1111-4111-8111-111111111111",
  workspaceBindingVersion: 1,
};
const second = {
  projectId: "22222222-2222-4222-8222-222222222222",
  workspaceBindingVersion: 3,
};

describe("ProjectSelectionStore", () => {
  test("keys drafts by local thread and does not carry selection to New", () => {
    const store = createProjectSelectionStore();
    expect(store.getForInitialize("new-thread")).toBeNull();
    expect(store.select("old-thread", first)).toBe(true);
    expect(store.getForInitialize("old-thread")).toEqual(first);
    expect(store.getForInitialize("new-thread")).toBeNull();
    expect(store.select("old-thread", second)).toBe(true);
    expect(store.getForInitialize("old-thread")).toEqual(second);
  });

  test("freezes a remote binding and leaves catalog validation to the owner", () => {
    const store = createProjectSelectionStore();
    store.select("local", first);
    store.bindRemote("local", "remote", first);
    expect(store.getForInitialize("local")).toEqual(first);
    expect(store.select("local", second)).toBe(false);
    store.reset("local");
    expect(store.getForInitialize("local")).toEqual(first);
    store.invalidateDrafts(new Set());
    expect(store.getForInitialize("local")).toEqual(first);
  });

  test("invalidates only unbound drafts removed from the selectable catalog", () => {
    const store = createProjectSelectionStore();
    store.select("draft", first);
    store.select("bound", second);
    store.bindRemote("bound", "remote", second);
    store.invalidateDrafts(new Set([second.projectId]));
    expect(store.getForInitialize("draft")).toBeNull();
    expect(store.getForInitialize("bound")).toEqual(second);
  });

  test("maps only valid remote project metadata", () => {
    expect(
      selectionFromRemoteCustom({
        projectId: first.projectId,
        workspaceBindingVersion: 2,
      }),
    ).toEqual({ projectId: first.projectId, workspaceBindingVersion: 2 });
    expect(
      selectionFromRemoteCustom({ projectId: first.projectId }),
    ).toBeNull();
    expect(
      selectionFromRemoteCustom({
        projectId: first.projectId,
        workspaceBindingVersion: 0,
      }),
    ).toBeNull();
  });
});
