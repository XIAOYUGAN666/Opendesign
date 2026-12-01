import { render, screen } from "@testing-library/react";

import { WorkspacePreflightBar } from "@/features/workspaces/components/workspace-preflight-bar";
import type { WorkspaceSendGateResult } from "@/features/workspaces/workspace-send-gate";

const workspace = {
  id: "11111111-1111-4111-8111-111111111111",
  isListed: true,
  systemKey: null,
  name: "结构项目",
  kind: "linked" as const,
  status: "active" as const,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "linked" as const,
    displayName: "结构项目",
    displayPath: "…/结构项目",
    status: "active" as const,
    bindingVersion: 2,
    syncPolicyVersion: 1,
    lastValidatedAt: null,
  },
  createdAt: null,
  updatedAt: null,
};

const gate: WorkspaceSendGateResult = {
  allowed: false,
  disabled: true,
  reasonCode: "WORKSPACE_BUSY",
  reason: "项目正在使用。",
};

describe("WorkspacePreflightBar", () => {
  test("keeps the workspace picker compact when sending is unavailable", () => {
    render(
      <WorkspacePreflightBar
        workspaces={[workspace]}
        selection={{ workspaceId: workspace.id, workspaceBindingVersion: 2 }}
        gate={gate}
        onSelect={jest.fn()}
        onCreateWorkspace={jest.fn()}
      />,
    );

    expect(screen.getByTestId("workspace-preflight-bar")).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "结构项目" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByText(/清理远程环境/u)).not.toBeInTheDocument();
  });
});
