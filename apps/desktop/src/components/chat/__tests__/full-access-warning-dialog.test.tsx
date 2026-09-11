import { fireEvent, render, screen } from "@testing-library/react";

import { FullAccessWarningDialog } from "@/components/chat/full-access-warning-dialog";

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

    expect(screen.getByText("确认完全访问权限")).toBeInTheDocument();
    expect(screen.getByText(/不授予 Windows 主机/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "取消" }));

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onConfirm).not.toHaveBeenCalled();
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
