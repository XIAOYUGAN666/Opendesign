import { fireEvent, render, screen } from "@testing-library/react";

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
  reasonCode: "E2B_UNAVAILABLE",
  reason: "当前执行环境尚未接通，消息暂不能发送。",
};

describe("ProjectPreflightBar", () => {
  test("keeps the project picker compact when sending is unavailable", () => {
    const onSelect = jest.fn();
    const onCreateProject = jest.fn();
    render(
      <ProjectPreflightBar
        projects={[project]}
        selection={{ projectId: project.id, workspaceBindingVersion: 2 }}
        gate={gate}
        onSelect={onSelect}
        onCreateProject={onCreateProject}
      />,
    );

    expect(screen.getByTestId("project-preflight-bar")).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: "结构项目" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("combobox", { name: "结构项目" }));
    fireEvent.click(screen.getByRole("option", { name: /结构项目/ }));
    expect(onSelect).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("combobox", { name: "结构项目" }));
    fireEvent.click(screen.getByRole("button", { name: "新建项目" }));
    expect(onCreateProject).toHaveBeenCalledTimes(1);
  });
});
