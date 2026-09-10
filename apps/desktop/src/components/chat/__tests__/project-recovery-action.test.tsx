import { fireEvent, render, screen } from "@testing-library/react";

import { ProjectRecoveryAction } from "@/components/chat/project-recovery-action";

describe("ProjectRecoveryAction", () => {
  test.each([
    ["api", "项目服务暂时不可用。", "重试项目服务", "onRetryApi"],
    ["agent", "Agent Server 暂时不可用。", "重试 Agent Server", "onRetryAgent"],
    ["project", "项目工作区不可用。", "重新关联文件夹", "onRelink"],
    [
      "binding",
      "工作区绑定已变化，请刷新项目后重新选择。",
      "刷新项目",
      "onReloadProject",
    ],
  ] as const)(
    "routes %s recovery to its owner",
    (kind, message, actionName, callbackName) => {
      const callback = jest.fn();
      render(
        <ProjectRecoveryAction kind={kind} {...{ [callbackName]: callback }} />,
      );

      expect(screen.getByRole("status")).toHaveTextContent(message);
      fireEvent.click(screen.getByRole("button", { name: actionName }));
      expect(callback).toHaveBeenCalledTimes(1);
    },
  );

  test("keeps migration and E2B states informational", () => {
    const callback = jest.fn();
    const { rerender } = render(
      <ProjectRecoveryAction kind="migration" onRetryApi={callback} />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("正在迁移");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();

    rerender(<ProjectRecoveryAction kind="e2b" onRetryApi={callback} />);
    expect(screen.getByRole("status")).toHaveTextContent("执行环境尚未接通");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(callback).not.toHaveBeenCalled();
  });
});
