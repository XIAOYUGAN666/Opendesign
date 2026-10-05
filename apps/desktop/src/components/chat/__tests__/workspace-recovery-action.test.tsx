import { fireEvent, render, screen } from "@testing-library/react";

import { WorkspaceRecoveryAction } from "@/components/chat/workspace-recovery-action";

describe("WorkspaceRecoveryAction", () => {
  test.each([
    ["api", "项目服务暂时不可用。", "重试项目服务", "onRetryApi"],
    ["agent", "Agent Server 暂时不可用。", "重试 Agent Server", "onRetryAgent"],
    ["workspace", "项目项目不可用。", "重新关联文件夹", "onRelink"],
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
    const onRetryApi = jest.fn();
    render(
      <WorkspaceRecoveryAction kind="api" compact onRetryApi={onRetryApi} />,
    );

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "重试项目服务" }));
    expect(onRetryApi).toHaveBeenCalledTimes(1);
  });
});
