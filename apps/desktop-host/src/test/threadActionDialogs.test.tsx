import { useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  ThreadDeleteDialog,
  ThreadRenameDialog,
  type ThreadActionTarget,
} from "@/components/assistant-ui/thread-action-dialogs";

function RenameHarness({
  onRename = vi.fn(async () => undefined),
}: {
  onRename?: (target: ThreadActionTarget, title: string) => Promise<void>;
}) {
  const [target, setTarget] = useState<ThreadActionTarget | undefined>();
  return (
    <>
      <button
        type="button"
        onClick={() => setTarget({ id: "thread-1", title: "原来的标题" })}
      >
        打开重命名
      </button>
      <ThreadRenameDialog
        target={target}
        onOpenChange={(open) => !open && setTarget(undefined)}
        onRename={onRename}
      />
    </>
  );
}

function DeleteHarness({
  onDelete = vi.fn(async () => undefined),
}: {
  onDelete?: (target: ThreadActionTarget) => Promise<void>;
}) {
  const [target, setTarget] = useState<ThreadActionTarget | undefined>();
  return (
    <>
      <button
        type="button"
        onClick={() => setTarget({ id: "thread-1", title: "待删除任务" })}
      >
        打开删除
      </button>
      <ThreadDeleteDialog
        target={target}
        onOpenChange={(open) => !open && setTarget(undefined)}
        onDelete={onDelete}
      />
    </>
  );
}

describe("thread action dialogs", () => {
  it("prefills and validates the rename dialog before saving with Enter", async () => {
    const user = userEvent.setup();
    const onRename = vi.fn(async () => undefined);
    render(<RenameHarness onRename={onRename} />);

    await user.click(screen.getByRole("button", { name: "打开重命名" }));
    const input = screen.getByLabelText("会话标题");
    expect(input).toHaveValue("原来的标题");
    expect(screen.getByRole("button", { name: "保存" })).toBeDisabled();

    await user.clear(input);
    await user.type(input, "a".repeat(65));
    expect(screen.getByRole("button", { name: "保存" })).toBeDisabled();

    await user.clear(input);
    await user.type(input, "新的标题");
    await user.keyboard("{Enter}");

    await waitFor(() =>
      expect(onRename).toHaveBeenCalledWith(
        { id: "thread-1", title: "原来的标题" },
        "新的标题",
      ),
    );
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "编辑会话标题" })).not.toBeInTheDocument(),
    );
  });

  it("keeps the rename dialog open and reports a failed save", async () => {
    const user = userEvent.setup();
    render(
      <RenameHarness
        onRename={vi.fn(async () => {
          throw new Error("保存失败");
        })}
      />,
    );

    await user.click(screen.getByRole("button", { name: "打开重命名" }));
    const input = screen.getByLabelText("会话标题");
    await user.clear(input);
    await user.type(input, "新的标题");
    await user.click(screen.getByRole("button", { name: "保存" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("保存失败");
    expect(screen.getByRole("dialog", { name: "编辑会话标题" })).toBeInTheDocument();
  });

  it("accurately describes and confirms permanent Agent Server deletion", async () => {
    const user = userEvent.setup();
    const onDelete = vi.fn(async () => undefined);
    render(<DeleteHarness onDelete={onDelete} />);

    await user.click(screen.getByRole("button", { name: "打开删除" }));
    expect(screen.getByText("永久删除此任务？")).toBeInTheDocument();
    expect(
      screen.getByText(/Agent Server 中的任务、消息与持久化状态将被永久删除/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "取消" }));
    expect(onDelete).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "打开删除" }));
    await user.click(screen.getByRole("button", { name: "永久删除" }));
    await waitFor(() =>
      expect(onDelete).toHaveBeenCalledWith({ id: "thread-1", title: "待删除任务" }),
    );
  });

  it("keeps a way to close deletion confirmation while deletion is pending", async () => {
    const user = userEvent.setup();
    let resolveDelete: (() => void) | undefined;
    const onDelete = vi.fn(
      () =>
        new Promise<void>((resolve) => {
          resolveDelete = resolve;
        }),
    );
    render(<DeleteHarness onDelete={onDelete} />);

    try {
      await user.click(screen.getByRole("button", { name: "打开删除" }));
      await user.click(screen.getByRole("button", { name: "永久删除" }));
      await waitFor(() => expect(onDelete).toHaveBeenCalledTimes(1));

      const close = screen.getByRole("button", { name: "关闭" });
      expect(close).toBeEnabled();
      await user.click(close);

      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    } finally {
      resolveDelete?.();
    }
  });
});
