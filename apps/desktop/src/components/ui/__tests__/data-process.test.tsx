import * as React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DataTable, type DataTableColumnDef } from "@/components/ui/data-table";
import { TableTree } from "@/components/ui/table-tree";
import { InlineEdit } from "@/components/ui/inline-edit";
import { Progress } from "@/components/ui/progress";
import { ProgressIndicator } from "@/components/ui/progress-indicator";
import { ProgressTracker } from "@/components/ui/progress-tracker";
import { Spinner } from "@/components/ui/spinner";

beforeAll(() => {
  // jsdom does not implement PointerEvent, which Base UI uses to activate checkboxes.
  if (!window.PointerEvent) {
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  }
});

const data = [
  { id: "b", name: "乙" },
  { id: "a", name: "甲" },
];
const columns: DataTableColumnDef<(typeof data)[number]>[] = [
  { accessorKey: "name", header: "名称" },
];

test("table_selection_and_sort_callbacks_are_controlled", () => {
  const onSortingChange = jest.fn();
  const onRowSelectionChange = jest.fn();
  render(
    <DataTable
      data={data}
      columns={columns}
      getRowId={(row) => row.id}
      sorting={[]}
      onSortingChange={onSortingChange}
      enableRowSelection
      rowSelection={{ outside: true }}
      onRowSelectionChange={onRowSelectionChange}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "排序 名称" }));
  expect(onSortingChange.mock.calls[0][0]([])).toEqual([
    { id: "name", desc: false },
  ]);
  expect(screen.getAllByRole("row")[1]).toHaveAttribute("data-row-id", "b");
  fireEvent.click(screen.getByRole("checkbox", { name: "选择 b" }));
  expect(onRowSelectionChange.mock.calls[0][0]({ outside: true })).toEqual({
    outside: true,
    b: true,
  });
  expect(screen.getByRole("checkbox", { name: "选择 b" })).not.toBeChecked();
});

test("table_page_selection_is_above_table_and_header_only_contains_sort_action", () => {
  const onRowSelectionChange = jest.fn();
  render(
    <DataTable
      data={data}
      columns={columns}
      getRowId={(row) => row.id}
      sorting={[]}
      onSortingChange={jest.fn()}
      enableRowSelection
      rowSelection={{ elsewhere: true }}
      onRowSelectionChange={onRowSelectionChange}
    />,
  );
  const headings = screen.getAllByRole("columnheader");
  expect(within(headings[0]).queryByRole("checkbox")).not.toBeInTheDocument();
  expect(
    within(headings[1]).getByRole("button", { name: "排序 名称" }),
  ).toBeEnabled();
  expect(within(headings[1]).queryByRole("checkbox")).not.toBeInTheDocument();
  const toolbar = screen.getByRole("group", { name: "表格选择" });
  const pageSelection = within(toolbar).getByRole("checkbox", {
    name: "选择当前页",
  });
  const table = screen.getByRole("table");
  expect(pageSelection.closest("thead")).toBeNull();
  expect(
    toolbar.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  fireEvent.click(pageSelection);
  expect(onRowSelectionChange.mock.calls[0][0]({ elsewhere: true })).toEqual({
    elsewhere: true,
    b: true,
    a: true,
  });
});

test("table_sort_button_exposes_action_and_supports_enter_space", async () => {
  const user = userEvent.setup();
  const onSortingChange = jest.fn();
  const props = {
    data,
    columns,
    getRowId: (row: (typeof data)[number]) => row.id,
    onSortingChange,
  };
  const { rerender } = render(<DataTable {...props} sorting={[]} />);
  const heading = screen.getByRole("columnheader", { name: /名称/ });
  const button = within(heading).getByRole("button", { name: "排序 名称" });
  expect(heading).toHaveAttribute("aria-sort", "none");
  await user.tab();
  expect(button).toHaveFocus();
  await user.keyboard("{Enter}");
  expect(onSortingChange.mock.calls[0][0]([])).toEqual([
    { id: "name", desc: false },
  ]);
  rerender(<DataTable {...props} sorting={[{ id: "name", desc: false }]} />);
  expect(heading).toHaveAttribute("aria-sort", "ascending");
  await user.keyboard(" ");
  expect(
    onSortingChange.mock.calls[1][0]([{ id: "name", desc: false }]),
  ).toEqual([{ id: "name", desc: true }]);
  expect(button).toHaveFocus();
  rerender(
    <DataTable {...props} sorting={[{ id: "name", desc: false }]} loading />,
  );
  expect(button).toBeDisabled();
  await user.click(button);
  await user.keyboard("{Enter} ");
  expect(onSortingChange).toHaveBeenCalledTimes(2);
  rerender(
    <DataTable
      {...props}
      sorting={[{ id: "name", desc: false }]}
      error="失败"
    />,
  );
  expect(button).toBeDisabled();
  await user.click(button);
  expect(onSortingChange).toHaveBeenCalledTimes(2);
});

test("table_readonly_sorting_displays_owner_state_without_enabling_interaction", () => {
  const props = {
    data,
    columns,
    getRowId: (row: (typeof data)[number]) => row.id,
  };
  const { rerender } = render(
    <DataTable {...props} sorting={[{ id: "name", desc: true }]} />,
  );
  const heading = screen.getByRole("columnheader", { name: "名称" });
  expect(heading).toHaveAttribute("aria-sort", "descending");
  expect(heading.querySelector("svg.lucide-arrow-down")).toBeInTheDocument();
  expect(heading).not.toHaveAttribute("tabindex");
  expect(within(heading).queryByRole("button")).not.toBeInTheDocument();
  expect(screen.getAllByRole("row")[1]).toHaveAttribute("data-row-id", "a");
  fireEvent.click(heading);
  fireEvent.keyDown(heading, { key: "Enter" });
  fireEvent.keyDown(heading, { key: " " });
  expect(heading).toHaveAttribute("aria-sort", "descending");
  expect(screen.getAllByRole("row")[1]).toHaveAttribute("data-row-id", "a");
  rerender(<DataTable {...props} sorting={[{ id: "name", desc: false }]} />);
  expect(heading).toHaveAttribute("aria-sort", "ascending");
  expect(heading.querySelector("svg.lucide-arrow-up")).toBeInTheDocument();
});

test("spinner_retains_motion_with_an_accessible_label_under_reduced_motion", () => {
  render(<Spinner aria-label="正在读取" />);
  const spinner = screen.getByRole("status", { name: "正在读取" });
  expect(spinner).toHaveClass("animate-spin");
  expect(spinner.getAttribute("class")).not.toMatch(
    /motion-reduce:[^\s]*(?:animate-none|duration-0)|motion-safe:animate-spin/,
  );
});

test("table_page_selection_preserves_other_pages_and_pagination_is_controlled", () => {
  const onRowSelectionChange = jest.fn();
  const onPaginationChange = jest.fn();
  render(
    <DataTable
      data={data}
      columns={columns}
      getRowId={(row) => row.id}
      pagination={{ pageIndex: 0, pageSize: 1 }}
      onPaginationChange={onPaginationChange}
      enableRowSelection
      rowSelection={{ elsewhere: true }}
      onRowSelectionChange={onRowSelectionChange}
    />,
  );
  fireEvent.click(screen.getByRole("checkbox", { name: "选择当前页" }));
  expect(onRowSelectionChange.mock.calls[0][0]({ elsewhere: true })).toEqual({
    elsewhere: true,
    b: true,
  });
  fireEvent.click(screen.getByRole("button", { name: "下一页" }));
  expect(
    onPaginationChange.mock.calls[0][0]({ pageIndex: 0, pageSize: 1 }),
  ).toEqual({ pageIndex: 1, pageSize: 1 });
  expect(screen.getByText("乙")).toBeVisible();
  expect(screen.queryByText("甲")).not.toBeInTheDocument();
});

test("tree_disclosure_preserves_row_identity", () => {
  const parent = {
    id: "parent",
    name: "父行",
    children: [{ id: "child", name: "子行", children: [] }],
  };
  const onExpandedChange = jest.fn();
  const props = {
    data: [parent],
    columns: [
      { id: "name", header: "名称", cell: (row: typeof parent) => row.name },
    ],
    getRowId: (row: typeof parent) => row.id,
    getRowLabel: (row: typeof parent) => row.name,
    getChildren: (row: typeof parent): (typeof parent)[] => row.children,
    onExpandedChange,
  };
  const { rerender } = render(<TableTree {...props} expandedIds={new Set()} />);
  const row = screen.getByText("父行").closest("tr");
  fireEvent.click(screen.getByRole("button", { name: "展开 父行" }));
  expect(onExpandedChange).toHaveBeenCalledWith(new Set(["parent"]));
  expect(screen.queryByText("子行")).not.toBeInTheDocument();
  rerender(<TableTree {...props} expandedIds={new Set(["parent"])} />);
  expect(screen.getByText("父行").closest("tr")).toBe(row);
  expect(screen.getByText("子行").closest("tr")).toHaveAttribute(
    "data-row-id",
    "child",
  );
  expect(screen.getByRole("button", { name: "收起 父行" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  expect(screen.queryByRole("treegrid")).not.toBeInTheDocument();
});

test("inline_edit_cancel_keeps_original_value", () => {
  const onSubmit = jest.fn();
  const onEditingChange = jest.fn();
  const props = { value: "原值", label: "名称", onSubmit, onEditingChange };
  const { rerender } = render(<InlineEdit {...props} isEditing />);
  fireEvent.change(screen.getByRole("textbox", { name: "名称" }), {
    target: { value: "草稿" },
  });
  fireEvent.click(screen.getByRole("button", { name: "取消" }));
  expect(onSubmit).not.toHaveBeenCalled();
  expect(onEditingChange).toHaveBeenCalledWith(false);
  rerender(<InlineEdit {...props} isEditing={false} />);
  expect(screen.getByText("原值")).toBeVisible();
  rerender(<InlineEdit {...props} isEditing />);
  expect(screen.getByRole("textbox")).toHaveValue("原值");
});

test("inline_edit_does_not_save_on_unrequested_blur", () => {
  const onSubmit = jest.fn();
  render(
    <InlineEdit
      value="原值"
      label="名称"
      onSubmit={onSubmit}
      isEditing
      onEditingChange={jest.fn()}
    />,
  );
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: "草稿" } });
  fireEvent.blur(input);
  expect(onSubmit).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "确认" }));
  expect(onSubmit).toHaveBeenCalledWith("草稿");
  expect(screen.getByRole("textbox")).toBeVisible();
});

test("inline_edit_errors_readonly_and_pending_remain_explicit", () => {
  const props = {
    value: "原值",
    label: "名称",
    onSubmit: jest.fn(),
    onEditingChange: jest.fn(),
  };
  const { rerender } = render(
    <InlineEdit {...props} isEditing error="名称重复" pending />,
  );
  expect(screen.getByRole("textbox")).toHaveAccessibleDescription("名称重复");
  expect(screen.getByRole("textbox")).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByRole("button", { name: "确认" })).toBeDisabled();
  rerender(<InlineEdit {...props} isEditing={false} readOnly />);
  expect(screen.getByText("原值")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("progress_distinguishes_indeterminate_and_confirmed", () => {
  const { rerender } = render(<Progress value={null} aria-label="处理进度" />);
  expect(screen.getByRole("progressbar")).not.toHaveAttribute("aria-valuenow");
  expect(screen.getByRole("progressbar")).toHaveAttribute("data-indeterminate");
  rerender(<Progress value={100} aria-label="处理进度" />);
  expect(screen.getByRole("progressbar")).toHaveAttribute(
    "aria-valuenow",
    "100",
  );
  expect(screen.getByRole("progressbar")).toHaveAttribute("data-complete");
});

test("steps_report_only_caller_supplied_state_and_control_navigation", () => {
  const onStepChange = jest.fn();
  render(
    <>
      <ProgressIndicator
        label="向导"
        currentStepId="second"
        onStepChange={onStepChange}
        steps={[
          { id: "first", label: "介绍" },
          { id: "second", label: "设置" },
          { id: "last", label: "完成", disabled: true },
        ]}
      />
      <ProgressTracker
        label="处理阶段"
        steps={[
          { id: "one", label: "读取", status: "complete" },
          {
            id: "two",
            label: "写入",
            status: "error",
            description: "等待重试",
          },
        ]}
      />
    </>,
  );
  const nav = screen.getByRole("navigation", { name: "向导" });
  expect(within(nav).getByRole("button", { name: "设置" })).toHaveAttribute(
    "aria-current",
    "step",
  );
  fireEvent.click(within(nav).getByRole("button", { name: "介绍" }));
  expect(onStepChange).toHaveBeenCalledWith("first");
  expect(within(nav).getByRole("button", { name: "完成" })).toBeDisabled();
  expect(screen.getByText("已完成")).toBeVisible();
  expect(screen.getByText("失败")).toBeVisible();
  expect(screen.getByText("等待重试")).toBeVisible();
});

test("progress_indicator_supports_arrow_navigation_without_selecting_disabled_steps", () => {
  render(
    <ProgressIndicator
      currentStepId="first"
      onStepChange={jest.fn()}
      steps={[
        { id: "first", label: "介绍" },
        { id: "disabled", label: "不可用", disabled: true },
        { id: "last", label: "设置" },
      ]}
    />,
  );
  const first = screen.getByRole("button", { name: "介绍" });
  first.focus();
  fireEvent.keyDown(first, { key: "ArrowRight" });
  expect(screen.getByRole("button", { name: "设置" })).toHaveFocus();
});

test("table_loading_empty_error_are_distinct", () => {
  const props = {
    data: [],
    columns,
    getRowId: (row: (typeof data)[number]) => row.id,
  };
  const { rerender } = render(<DataTable {...props} loading />);
  expect(screen.getByRole("table")).toHaveAttribute("aria-busy", "true");
  expect(screen.getByRole("status")).toHaveTextContent("加载中");
  rerender(<DataTable {...props} emptyState="暂无记录" />);
  expect(screen.getByText("暂无记录")).toBeVisible();
  rerender(<DataTable {...props} error="无法读取" />);
  expect(screen.getByRole("alert")).toHaveTextContent("无法读取");
});

test("table_without_pagination_does_not_silently_limit_rows", () => {
  const rows = Array.from({ length: 14 }, (_, index) => ({
    id: String(index),
    name: `名称 ${index}`,
  }));
  render(
    <DataTable columns={columns} data={rows} getRowId={(row) => row.id} />,
  );
  expect(screen.getAllByRole("row")).toHaveLength(15);
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
});

test("server_table_preserves_authoritative_order_and_current_page", () => {
  render(
    <DataTable
      columns={columns}
      data={data}
      getRowId={(row) => row.id}
      sorting={[{ id: "name", desc: true }]}
      onSortingChange={jest.fn()}
      manualSorting
      pagination={{ pageIndex: 3, pageSize: 2 }}
      onPaginationChange={jest.fn()}
      manualPagination
      pageCount={5}
    />,
  );
  expect(screen.getAllByRole("row")[1]).toHaveAttribute("data-row-id", "b");
  expect(screen.getAllByRole("row")).toHaveLength(3);
  expect(screen.getByText("第 4 页，共 5 页")).toBeVisible();
});

test("inline_edit_escape_cancels_and_returns_focus_after_owner_closes", () => {
  function Example() {
    const [editing, setEditing] = React.useState(false);
    return (
      <InlineEdit
        value="原值"
        label="名称"
        isEditing={editing}
        onEditingChange={setEditing}
        onSubmit={jest.fn()}
      />
    );
  }
  render(<Example />);
  fireEvent.click(screen.getByRole("button", { name: "编辑 名称" }));
  expect(screen.getByRole("textbox")).toHaveFocus();
  fireEvent.keyDown(screen.getByRole("textbox"), { key: "Escape" });
  expect(screen.getByRole("button", { name: "编辑 名称" })).toHaveFocus();
  expect(screen.getByText("原值")).toBeVisible();
});
