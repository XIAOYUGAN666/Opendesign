import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { SidebarProvider } from "@/components/ui/sidebar";
import { WorkspaceGroupHeader } from "@/features/workspaces/components/workspace-group-header";
import { workspaceThreadProjection } from "@/features/workspaces/workspace-thread-projection";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";

jest.mock("@/hooks/use-mobile", () => ({ useIsMobile: () => false }));

jest.mock("@/features/workspaces/desktop-client", () => ({
  getWorkspaceDisplay: jest.fn().mockResolvedValue({
    workspaceId: "a",
    workspaceBindingVersion: 1,
    displayPath: "D:\\Engineering",
  }),
}));
const workspace: WorkspaceSummary = {
  id: "a",
  name: "结构设计",
  isListed: true,
  systemKey: null,
  kind: "linked",
  status: "active",
  sortOrder: 0,
  createdAt: "2026-09-27T10:00:00Z",
  updatedAt: null,
  primaryWorkspace: {
    id: "b",
    kind: "linked",
    displayName: "Engineering",
    displayPath: "…/Engineering",
    status: "active",
    bindingVersion: 1,
    lastValidatedAt: null,
  },
};
function setup(
  remove = jest.fn().mockResolvedValue(undefined),
  rename = jest.fn().mockResolvedValue(undefined),
) {
  const group = workspaceThreadProjection({
    workspaces: [workspace],
    threadItems: [],
  }).activeGroups[0]!;
  const toggle = jest.fn();
  const newChat = jest.fn();
  render(
    <SidebarProvider>
      <WorkspaceGroupHeader
        group={group}
        onToggle={toggle}
        onRemoveWorkspace={remove}
        onRenameWorkspace={rename}
        onNewWorkspaceChat={newChat}
        onTogglePin={jest.fn()}
        pinned={false}
      />
    </SidebarProvider>,
  );
  return { remove, rename, toggle, newChat };
}

test("project row exposes its own action trigger without toggling", () => {
  const { newChat, toggle } = setup();
  const menu = screen.getByRole("button", { name: "结构设计的更多操作" });
  const create = screen.getByRole("button", { name: "在结构设计中新对话" });
  expect(create.nextElementSibling).toBe(menu);
  fireEvent.click(create);
  expect(newChat).toHaveBeenCalledWith(workspace);
  expect(toggle).not.toHaveBeenCalled();
});
test("unlisted workspaces move their threads without changing bindings", () => {
  const thread = {
    id: "t",
    remoteId: "t",
    status: "regular" as const,
    custom: { workspaceId: "a", workspaceBindingVersion: 1 },
  };
  const removed = workspaceThreadProjection({
    workspaces: [{ ...workspace, isListed: false }],
    threadItems: [thread],
    activeThreadId: "t",
  });
  expect(removed.activeGroups[0]?.key).toBe("ungrouped");
  expect(removed.activeGroups[0]?.threads[0]).toBe(thread);
  expect(removed.activeThreadGroupKey).toBe("ungrouped");
  const restored = workspaceThreadProjection({
    workspaces: [workspace],
    threadItems: [thread],
  });
  expect(restored.activeGroups[0]?.threads[0]?.custom?.workspaceId).toBe("a");
});

test("ungrouped chats retain incremental pagination", () => {
  const threads = Array.from({ length: 45 }, (_, index) => ({
    id: `thread-${index}`,
    remoteId: `thread-${index}`,
    status: "regular" as const,
    custom: { workspaceId: "a", workspaceBindingVersion: 1 },
  }));
  const options = {
    workspaces: [{ ...workspace, isListed: false }],
    threadItems: threads,
  };
  expect(
    workspaceThreadProjection(options).activeGroups[0]?.visibleThreads,
  ).toHaveLength(20);
  const expanded = workspaceThreadProjection({
    ...options,
    workspaceVisibleLimits: new Map([["ungrouped", 40]]),
  });
  expect(expanded.activeGroups[0]?.visibleThreads).toHaveLength(40);
  expect(expanded.activeGroups[0]?.hiddenLoadedCount).toBe(5);
  expect(expanded.activeGroups[0]?.readOnly).toBe(false);
});
