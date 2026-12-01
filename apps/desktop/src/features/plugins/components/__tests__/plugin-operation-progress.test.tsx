import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginOperationProgress } from "@/features/plugins/components/plugins/plugin-operation-progress";
import type { PluginOperationV3 } from "@/features/plugins/view-types";

function operation(
  overrides: Partial<PluginOperationV3> = {},
): PluginOperationV3 {
  return {
    schemaVersion: 3,
    operationId: "8b2f6c3d-5a36-4d34-9b93-b2e3ebc5c1e2",
    packageId: "rhino",
    kind: "install",
    state: "running",
    stage: "downloading",
    revision: 3,
    bytesCompleted: 512,
    bytesTotal: 1024,
    cancelRequested: false,
    canCancel: true,
    startedAtMs: 1,
    updatedAtMs: 2,
    error: null,
    ...overrides,
  };
}

describe("PluginOperationProgress", () => {
  it("offers an explicit original-operation retry only for a retained busy uninstall", async () => {
    const onRetry = jest.fn(async () => undefined);
    const failed = operation({
      kind: "uninstall",
      state: "failed",
      stage: "removing",
      error: "pluginBusy",
    });
    const { rerender } = render(
      <PluginOperationProgress operation={failed} onRetry={onRetry} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "重试本次卸载" }));
    expect(onRetry).toHaveBeenCalledWith(failed.operationId);
    rerender(
      <PluginOperationProgress
        operation={{ ...failed, error: "resultUnknown" }}
        onRetry={onRetry}
      />,
    );
    expect(
      screen.queryByRole("button", { name: "重试本次卸载" }),
    ).not.toBeInTheDocument();
    rerender(<PluginOperationProgress operation={failed} />);
    expect(
      screen.queryByRole("button", { name: "重试本次卸载" }),
    ).not.toBeInTheDocument();
  });
  it("offers explicit reconciliation after an uninstall I/O failure without treating it as engineering success", async () => {
    const onRetry = jest.fn(async () => undefined);
    const failed = operation({
      kind: "uninstall",
      state: "failed",
      stage: "removing",
      error: "storageUnavailable",
    });
    render(<PluginOperationProgress operation={failed} onRetry={onRetry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("卸载未完成");
    await userEvent.click(screen.getByRole("button", { name: "复核本次卸载" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(onRetry).toHaveBeenCalledWith(failed.operationId);
  });
  it("shows download bytes alongside overall installation progress", () => {
    render(<PluginOperationProgress operation={operation()} />);

    expect(screen.getAllByText("下载插件包")[0]).toBeVisible();
    expect(screen.getByText("512 B / 1.0 KB")).toBeVisible();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "37",
    );
  });

  it("shows installation as part of overall progress and keeps cancel pending", () => {
    render(
      <PluginOperationProgress
        onCancel={jest.fn(async () => undefined)}
        operation={operation({
          stage: "publishing",
          cancelRequested: true,
          canCancel: false,
        })}
      />,
    );

    expect(screen.getByText("正在取消…")).toBeVisible();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "88",
    );
    expect(
      screen.queryByRole("button", { name: "取消" }),
    ).not.toBeInTheDocument();
  });

  it("submits cancellation for the visible operation only and waits for owner acknowledgement", async () => {
    const onCancel = jest.fn(async () => undefined);
    const { rerender } = render(
      <PluginOperationProgress operation={operation()} onCancel={onCancel} />,
    );
    await userEvent.click(screen.getByRole("button", { name: /^取消$/u }));
    expect(onCancel).toHaveBeenCalledWith(
      "8b2f6c3d-5a36-4d34-9b93-b2e3ebc5c1e2",
    );
    expect(screen.queryByText("安装已取消")).not.toBeInTheDocument();
    rerender(
      <PluginOperationProgress
        operation={operation({
          state: "cancelled",
          canCancel: false,
          cancelRequested: true,
        })}
        onCancel={onCancel}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("安装已取消");
    expect(
      screen.queryByRole("button", { name: /^取消$/u }),
    ).not.toBeInTheDocument();
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("caps the download phase and keeps the displayed progress if the total is lost", () => {
    const { rerender } = render(
      <PluginOperationProgress
        operation={operation({ bytesCompleted: 2048, bytesTotal: 1024 })}
      />,
    );
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "75",
    );
    rerender(
      <PluginOperationProgress operation={operation({ bytesTotal: null })} />,
    );
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "75",
    );
  });

  it("keeps interrupted failures visible with safe guidance", () => {
    render(
      <PluginOperationProgress
        operation={operation({
          state: "failed",
          stage: "extracting",
          error: "operationInterrupted",
        })}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "上次安装因 OpenDesign 关闭而中断，请重试。",
    );
  });

  it("reports an uncertain Rhino Yak result without blaming the signed release", () => {
    render(
      <PluginOperationProgress
        operation={operation({
          state: "failed",
          stage: "activating",
          error: "invalidContract",
        })}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("安装结果待确认");
    expect(screen.getByRole("alert")).toHaveTextContent("请刷新 Rhino 状态");
    expect(screen.getByRole("alert")).not.toHaveTextContent("签名发布信息");
  });

  it.each(["install", "update"] as const)(
    "does not replay a completed %s as a persistent notification",
    (kind) => {
      const { container } = render(
        <PluginOperationProgress
          operation={operation({
            kind,
            state: "succeeded",
            stage: "completed",
          })}
        />,
      );

      expect(container).toBeEmptyDOMElement();
    },
  );
  it("lets a user dismiss a failed update notification without hiding a new operation", async () => {
    const failed = operation({
      kind: "update",
      state: "failed",
      error: "downloadFailed",
    });
    const { rerender } = render(<PluginOperationProgress operation={failed} />);
    await userEvent.click(screen.getByRole("button", { name: "关闭更新提示" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    rerender(
      <PluginOperationProgress
        operation={{
          ...failed,
          operationId: "50b2cbf2-4af0-4c4a-8ca4-7a31c3b69138",
        }}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("更新未完成");
  });
});
it.each(["install", "update", "uninstall", "purge"] as const)(
  "leaves no layout element after successful %s",
  (kind) => {
    const view = render(
      <PluginOperationProgress
        operation={operation({
          kind,
          targetVersion: "1.2.3",
          state: "succeeded",
          stage: "completed",
        })}
      />,
    );
    expect(view.container).toBeEmptyDOMElement();
  },
);

it("keeps the pause and recovery actions in one installation status section", async () => {
  const pause = jest.fn().mockResolvedValue(undefined);
  const onContinue = jest.fn();
  const onDiscard = jest.fn();
  const running = operation({
    kind: "update",
    targetVersion: "1.2.3",
    bytesCompleted: 256,
    bytesTotal: 1024,
  });
  const view = render(
    <PluginOperationProgress operation={running} onCancel={pause} />,
  );
  const section = screen.getByRole("region", { name: "插件安装状态" });
  const progress = screen.getByRole("progressbar");
  await userEvent.click(screen.getByRole("button", { name: "暂停" }));
  expect(pause).toHaveBeenCalledWith(running.operationId);
  view.rerender(
    <PluginOperationProgress
      operation={{ ...running, state: "cancelled", canDiscard: true }}
      onContinue={onContinue}
      onDiscard={onDiscard}
    />,
  );
  expect(screen.getByRole("region", { name: "插件安装状态" })).toBe(section);
  expect(section).toHaveTextContent("更新已暂停");
  const paused = screen.getByRole("progressbar", { name: "已暂停的处理进度" });
  expect(paused).toBe(progress);
  expect(paused).toHaveAttribute("aria-valuenow", "18");
  await userEvent.click(screen.getByRole("button", { name: "继续" }));
  await userEvent.click(screen.getByRole("button", { name: "退出" }));
  expect(onContinue).toHaveBeenCalledTimes(1);
  expect(onDiscard).toHaveBeenCalledTimes(1);
});

it("keeps a single progress bar from submission through reconnect, installation and confirmed completion", () => {
  const update = operation({ kind: "update", targetVersion: "1.2.3" });
  const view = render(<PluginOperationProgress starting submitting />);
  const progress = screen.getByRole("progressbar");
  expect(progress).toHaveAttribute("aria-valuenow", "0");
  const show = (changes: Partial<PluginOperationV3>) =>
    view.rerender(
      <PluginOperationProgress operation={{ ...update, ...changes }} />,
    );

  show({});
  expect(progress).toHaveAttribute("aria-valuenow", "37");
  show({ downloadStatus: "reconnecting" });
  expect(screen.getByRole("status")).toHaveTextContent("正在重连");
  show({ downloadStatus: "restarting", bytesCompleted: 0 });
  expect(screen.getByRole("status")).toHaveTextContent("正在重新下载");
  expect(progress).toHaveAttribute("aria-valuenow", "37");
  show({ stage: "verifying" });
  expect(screen.getByRole("status")).toHaveTextContent("正在校验插件包");
  expect(progress).toHaveAttribute("aria-valuenow", "75");
  show({ stage: "publishing" });
  expect(screen.getByRole("status")).toHaveTextContent("正在安装插件包");
  expect(progress).toHaveAttribute("aria-valuenow", "88");
  show({ stage: "completed", state: "succeeded" });
  expect(screen.getByRole("status")).toHaveTextContent("更新完成");
  expect(progress).toHaveAttribute("aria-valuenow", "100");

  view.rerender(<PluginOperationProgress starting submitting />);
  expect(progress).toHaveAttribute("aria-valuenow", "0");
});
