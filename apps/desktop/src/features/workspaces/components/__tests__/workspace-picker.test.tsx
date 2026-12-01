import { act, fireEvent, render, screen } from "@testing-library/react";
import React, { createContext, useContext } from "react";

import { WorkspacePicker } from "@/features/workspaces/components/workspace-picker";

const mockComboboxContext = createContext<{
  open: boolean;
  setOpen: (open: boolean) => void;
  items: readonly unknown[];
  selectedValue: unknown;
  onValueChange: (value: unknown) => void;
}>({
  open: false,
  setOpen: () => undefined,
  items: [],
  selectedValue: null,
  onValueChange: () => undefined,
});
type MockChangeDetails = {
  reason: string;
  cancel: () => void;
};
let comboboxOnOpenChange:
  ((open: boolean, details: MockChangeDetails) => void) | undefined;
type MockTriggerElement = React.ReactElement<{
  children?: React.ReactNode;
  onClick?: React.MouseEventHandler<HTMLButtonElement>;
}>;

jest.mock("@base-ui/react/combobox", () => {
  const Root = ({
    open,
    onOpenChange,
    onValueChange,
    items,
    value,
    children,
  }: {
    open: boolean;
    onOpenChange: (open: boolean, details: MockChangeDetails) => void;
    onValueChange: (value: unknown) => void;
    items: readonly unknown[];
    value: unknown;
    children: React.ReactNode;
  }) => {
    comboboxOnOpenChange = onOpenChange;
    const setOpen = (nextOpen: boolean) =>
      onOpenChange(nextOpen, {
        reason: "outside-press",
        cancel: () => undefined,
      });
    return (
      <mockComboboxContext.Provider
        value={{ open, setOpen, items, selectedValue: value, onValueChange }}
      >
        {children}
      </mockComboboxContext.Provider>
    );
  };
  const Trigger = ({
    render: trigger,
    children,
  }: {
    render: MockTriggerElement;
    children: React.ReactNode;
  }) => {
    const { setOpen } = useContext(mockComboboxContext);
    return React.cloneElement(trigger, {
      children,
      onClick: (event: React.MouseEvent<HTMLButtonElement>) => {
        trigger.props.onClick?.(event);
        setOpen(true);
      },
    });
  };
  const Portal = ({ children }: { children: React.ReactNode }) => (
    <>{children}</>
  );
  const Positioner = ({ children }: { children: React.ReactNode }) => (
    <>{children}</>
  );
  const Popup = ({ children }: { children: React.ReactNode }) => {
    const { open } = useContext(mockComboboxContext);
    return open ? <div>{children}</div> : null;
  };
  const Input = (props: React.ComponentProps<"input">) => <input {...props} />;
  const Empty = () => null;
  const List = ({ children }: { children: React.ReactNode }) => {
    const { items } = useContext(mockComboboxContext);
    return (
      <div>
        {typeof children === "function"
          ? items.map((item) =>
              (children as (item: unknown) => React.ReactNode)(item),
            )
          : children}
      </div>
    );
  };
  const Group = ({ children }: { children: React.ReactNode }) => (
    <div>{children}</div>
  );
  const GroupLabel = ({ children }: { children: React.ReactNode }) => (
    <div>{children}</div>
  );
  const Item = ({
    value,
    disabled,
    children,
  }: {
    value: unknown;
    disabled?: boolean;
    children: React.ReactNode;
  }) => {
    const { onValueChange, selectedValue } = useContext(mockComboboxContext);
    return (
      <button
        type="button"
        role="option"
        aria-selected={selectedValue === value}
        disabled={disabled}
        onClick={() => onValueChange(value)}
      >
        {children}
      </button>
    );
  };
  const ItemIndicator = ({ children }: { children: React.ReactNode }) => (
    <>{children}</>
  );

  return {
    Combobox: {
      Root,
      Trigger,
      Portal,
      Positioner,
      Popup,
      Input,
      Empty,
      List,
      Group,
      GroupLabel,
      Item,
      ItemIndicator,
    },
  };
});

function workspace(
  id: string,
  name: string,
  status: "active" | "unavailable" = "active",
) {
  return {
    id,
    isListed: true,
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

describe("WorkspacePicker", () => {
  beforeEach(() => {
    comboboxOnOpenChange = undefined;
  });

  test("keeps unavailable workspaces selectable for workspace recovery", () => {
    const onSelect = jest.fn();
    const onCreateWorkspace = jest.fn();
    render(
      <WorkspacePicker
        workspaces={[
          workspace("11111111-1111-4111-8111-111111111111", "结构项目"),
          workspace(
            "22222222-2222-4222-8222-222222222222",
            "不可用项目",
            "unavailable",
          ),
        ]}
        onSelect={onSelect}
        onCreateWorkspace={onCreateWorkspace}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(screen.getByPlaceholderText("搜索项目")).toBeInTheDocument();
    expect(screen.getByText("结构项目")).toBeInTheDocument();
    expect(screen.getByText("不可用项目")).toBeInTheDocument();
    const unavailableOption = screen.getByRole("option", {
      name: /不可用项目\s*，暂不可用/,
    });
    expect(unavailableOption).not.toBeDisabled();
    fireEvent.click(unavailableOption);
    expect(onSelect).toHaveBeenCalledWith(
      expect.objectContaining({ name: "不可用项目" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(screen.getByText("新建项目")).toBeInTheDocument();
    expect(screen.queryByText("新建托管项目")).not.toBeInTheDocument();
    expect(screen.queryByText("关联本地文件夹")).not.toBeInTheDocument();

    fireEvent.click(screen.getByText("新建项目"));
    expect(onCreateWorkspace).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    fireEvent.click(screen.getByText("结构项目"));
    expect(onSelect).toHaveBeenCalledWith(
      expect.objectContaining({ name: "结构项目" }),
    );
  });

  test("stays open while filtering and closes on an outside press", () => {
    render(
      <WorkspacePicker
        workspaces={[
          workspace("11111111-1111-4111-8111-111111111111", "结构项目"),
        ]}
        onSelect={jest.fn()}
        onCreateWorkspace={jest.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(screen.getByPlaceholderText("搜索项目")).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("搜索项目"), {
      target: { value: "结构" },
    });
    expect(screen.getByPlaceholderText("搜索项目")).toBeInTheDocument();

    act(() =>
      comboboxOnOpenChange?.(false, {
        reason: "outside-press",
        cancel: jest.fn(),
      }),
    );
    expect(screen.queryByPlaceholderText("搜索项目")).not.toBeInTheDocument();
  });

  test("keeps the selected workspace in its original list position", () => {
    const first = workspace(
      "11111111-1111-4111-8111-111111111111",
      "第一个项目",
    );
    const selected = workspace(
      "22222222-2222-4222-8222-222222222222",
      "原位选中项目",
    );
    const third = workspace(
      "33333333-3333-4333-8333-333333333333",
      "第三个项目",
    );
    render(
      <WorkspacePicker
        workspaces={[first, selected, third]}
        selectedWorkspaceId={selected.id}
        onSelect={jest.fn()}
        onCreateWorkspace={jest.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "原位选中项目" }));
    expect(
      screen.getAllByRole("option").map((option) => option.textContent),
    ).toEqual(["第一个项目", "原位选中项目", "第三个项目"]);
  });
});
