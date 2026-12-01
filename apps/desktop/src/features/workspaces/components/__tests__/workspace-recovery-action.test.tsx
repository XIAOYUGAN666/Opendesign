import { fireEvent, render, screen } from "@testing-library/react";

import { WorkspaceRecoveryAction } from "@/features/workspaces/components/workspace-recovery-action";

describe("WorkspaceRecoveryAction", () => {
  test.each([
    ["catalog", "暂时无法读取项目。", "重试", "onRetryCatalog"],
    ["execution", "暂时无法检查项目是否可以执行。", "重试", "onRetryExecution"],
    ["workspace", "暂时无法访问项目文件夹。", "重新关联文件夹", "onRelink"],
    [
      "binding",
      "项目绑定已变化，请刷新项目后重新选择。",
      "刷新项目",
      "onReloadWorkspace",
    ],
  ] as const)(
    "routes %s recovery to its owner",
    (kind, message, actionName, callbackName) => {
      const callback = jest.fn();
      render(
        <WorkspaceRecoveryAction
          kind={kind}
          {...{ [callbackName]: callback }}
        />,
      );

      expect(screen.getByRole("status")).toHaveTextContent(message);
      fireEvent.click(screen.getByRole("button", { name: actionName }));
      expect(callback).toHaveBeenCalledTimes(1);
    },
  );

  test("renders only the recovery control in compact mode", () => {
    const onRetryCatalog = jest.fn();
    render(
      <WorkspaceRecoveryAction
        kind="catalog"
        compact
        onRetryCatalog={onRetryCatalog}
      />,
    );

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "重试" }));
    expect(onRetryCatalog).toHaveBeenCalledTimes(1);
  });
});
