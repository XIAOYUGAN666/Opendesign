import { fireEvent, render, screen } from "@testing-library/react";
import React, { createContext, useContext } from "react";

import { ProjectPreflightBar } from "@/components/chat/project-preflight-bar";
import type { ProjectSendGateResult } from "@/lib/projects/project-send-gate";

const mockPopoverContext = createContext<{
  open: boolean;
  setOpen: (open: boolean) => void;
}>({ open: false, setOpen: () => undefined });
type MockTriggerElement = React.ReactElement<{
  children?: React.ReactNode;
  onClick?: React.MouseEventHandler<HTMLButtonElement>;
}>;

jest.mock("@/components/ui/popover", () => ({
  Popover: ({
    open,
    onOpenChange,
    children,
  }: {
    open: boolean;
    onOpenChange: (open: boolean) => void;
    children: React.ReactNode;
  }) => (
    <mockPopoverContext.Provider value={{ open, setOpen: onOpenChange }}>
      {children}
    </mockPopoverContext.Provider>
  ),
  PopoverTrigger: ({
    render: trigger,
    children,
  }: {
    render: MockTriggerElement;
    children: React.ReactNode;
  }) => {
    const { setOpen } = useContext(mockPopoverContext);
    return React.cloneElement(trigger, {
      children,
      onClick: (event: React.MouseEvent<HTMLButtonElement>) => {
        trigger.props.onClick?.(event);
        setOpen(true);
      },
    });
  },
  PopoverContent: ({ children }: { children: React.ReactNode }) => {
    const { open } = useContext(mockPopoverContext);
    return open ? <div>{children}</div> : null;
  },
}));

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
  beforeEach(() => window.localStorage.clear());

  test("keeps the project picker and visible reason on an empty thread", () => {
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
      screen.getByRole("button", { name: "结构项目" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("执行环境尚未接通");
    fireEvent.click(screen.getByRole("button", { name: "结构项目" }));
    fireEvent.click(screen.getByRole("option", { name: /结构项目/ }));
    expect(onSelect).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "结构项目" }));
    fireEvent.click(screen.getByRole("option", { name: "新建项目" }));
    expect(onCreateProject).toHaveBeenCalledTimes(1);
  });
});
