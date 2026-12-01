import { fireEvent, render, screen } from "@testing-library/react";

import { FullAccessWarningDialog } from "@/features/permissions/components/full-access-warning-dialog";

describe("FullAccessWarningDialog", () => {
  test("cancelling or closing performs no profile mutation", () => {
    const onConfirm = jest.fn();
    const onOpenChange = jest.fn();
    render(
      <FullAccessWarningDialog
        open
        onConfirm={onConfirm}
        onOpenChange={onOpenChange}
      />,
    );

    expect(screen.getByText("要开启完全访问权限吗？")).toBeInTheDocument();
    expect(
      screen.getByText(/正在运行或等待审批的任务保留原权限/),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "取消" }));

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  test("keeps the confirm label and disables it while switching", () => {
    render(
      <FullAccessWarningDialog
        open
        confirming
        onConfirm={jest.fn()}
        onOpenChange={jest.fn()}
      />,
    );

    const confirm = screen.getByRole("button", { name: "确认并切换" });
    expect(confirm).toBeDisabled();
    expect(screen.getByRole("status", { name: "加载中" })).toBeInTheDocument();
  });

  test("requires the explicit confirmation action", () => {
    const onConfirm = jest.fn();
    render(
      <FullAccessWarningDialog
        open
        onConfirm={onConfirm}
        onOpenChange={jest.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "确认并切换" }));

    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
