import { render, screen } from "@testing-library/react";

import { ProjectPreflightBar } from "@/components/chat/project-preflight-bar";
import type { ProjectSendGateResult } from "@/lib/projects/project-send-gate";

const project = {
  id: "11111111-1111-4111-8111-111111111111",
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

const gate: ProjectSendGateResult = {
  allowed: false,
  disabled: true,
  reasonCode: "PROJECT_WORKSPACE_BUSY",
  reason: "项目正在使用。",
};

describe("ProjectPreflightBar", () => {
  test("keeps the project picker compact when sending is unavailable", () => {
    render(
      <ProjectPreflightBar
        projects={[project]}
        selection={{ projectId: project.id, workspaceBindingVersion: 2 }}
        gate={gate}
        onSelect={jest.fn()}
        onCreateProject={jest.fn()}
      />,
    );

    expect(screen.getByTestId("project-preflight-bar")).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "结构项目" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByText(/清理远程环境/u)).not.toBeInTheDocument();
  });
});
