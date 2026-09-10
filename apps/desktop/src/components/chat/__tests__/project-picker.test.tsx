import { act, fireEvent, render, screen } from "@testing-library/react";
import React, { createContext, useContext } from "react";

import { ProjectPicker } from "@/components/chat/project-picker";

const mockPopoverContext = createContext<{
  open: boolean;
  setOpen: (open: boolean) => void;
}>({ open: false, setOpen: () => undefined });
let popoverOnOpenChange:
  | ((
      open: boolean,
      details: { reason: "focus-out" | "outside-press" },
    ) => void)
  | undefined;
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
  }) => {
    popoverOnOpenChange = onOpenChange as typeof popoverOnOpenChange;
    return (
      <mockPopoverContext.Provider value={{ open, setOpen: onOpenChange }}>
        {children}
      </mockPopoverContext.Provider>
    );
  },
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

function project(
  id: string,
  name: string,
  status: "active" | "unavailable" = "active",
) {
  return {
    id,
    systemKey: null,
    name,
    kind: "managed" as const,
    status,
    sortOrder: 0,
    primaryWorkspace: {
      id: "33333333-3333-4333-8333-333333333333",
      kind: "managed" as const,
      displayName: name,
      displayPath: `…/${name}`,
      status:
        status === "active" ? ("active" as const) : ("unavailable" as const),
      bindingVersion: 1,
      syncPolicyVersion: 1,
      lastValidatedAt: null,
    },
    createdAt: null,
    updatedAt: null,
  };
}

describe("ProjectPicker", () => {
  beforeEach(() => {
    popoverOnOpenChange = undefined;
  });

  test("opens with keyboard-searchable projects and one unified creation action", () => {
    const onSelect = jest.fn();
    const onCreateProject = jest.fn();
    render(
      <ProjectPicker
        projects={[
          project("11111111-1111-4111-8111-111111111111", "结构项目"),
          project(
            "22222222-2222-4222-8222-222222222222",
            "不可用项目",
            "unavailable",
          ),
        ]}
        onSelect={onSelect}
        onCreateProject={onCreateProject}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(screen.getByPlaceholderText("搜索项目…")).toBeInTheDocument();
    expect(screen.getByText("结构项目")).toBeInTheDocument();
    expect(screen.getByText("不可用项目")).toBeInTheDocument();
    expect(screen.getByText(/暂不可用/)).toBeInTheDocument();
    expect(screen.getByText("新建项目")).toBeInTheDocument();
    expect(screen.queryByText("新建托管项目")).not.toBeInTheDocument();
    expect(screen.queryByText("关联本地文件夹")).not.toBeInTheDocument();

    fireEvent.click(screen.getByText("新建项目"));
    expect(onCreateProject).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    fireEvent.click(screen.getByText("结构项目"));
    expect(onSelect).toHaveBeenCalledWith(
      expect.objectContaining({ name: "结构项目" }),
    );
  });

  test("keeps the card open across a focus-out but closes on an outside press", () => {
    render(
      <ProjectPicker
        projects={[project("11111111-1111-4111-8111-111111111111", "结构项目")]}
        onSelect={jest.fn()}
        onCreateProject={jest.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(screen.getByPlaceholderText("搜索项目…")).toBeInTheDocument();

    act(() => popoverOnOpenChange?.(false, { reason: "focus-out" }));
    expect(screen.getByPlaceholderText("搜索项目…")).toBeInTheDocument();

    act(() => popoverOnOpenChange?.(false, { reason: "outside-press" }));
    expect(screen.queryByPlaceholderText("搜索项目…")).not.toBeInTheDocument();
  });

  test("orders recent project ids before the API order", () => {
    const { orderProjectsByRecent } = jest.requireActual(
      "@/components/chat/project-picker",
    ) as typeof import("@/components/chat/project-picker");
    const first = project("11111111-1111-4111-8111-111111111111", "先返回");
    const second = project("22222222-2222-4222-8222-222222222222", "最近使用");
    expect(
      orderProjectsByRecent([first, second], [second.id]).map(
        (item) => item.id,
      ),
    ).toEqual([second.id, first.id]);
  });
});
