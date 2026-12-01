import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import {
  CreateWorkspaceDialog,
  type CreateWorkspaceDialogProps,
} from "@/features/workspaces/components/create-workspace-dialog";

const workspace = {
  id: "11111111-1111-4111-8111-111111111111",
  isListed: true,
  systemKey: null,
  name: "桥梁项目",
  kind: "managed" as const,
  status: "active" as const,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "managed" as const,
    displayName: "桥梁项目",
    displayPath: "…/桥梁项目",
    status: "active" as const,
    bindingVersion: 2,
    syncPolicyVersion: 1,
    lastValidatedAt: null,
  },
  createdAt: null,
  updatedAt: null,
};

function renderDialog(overrides: Partial<CreateWorkspaceDialogProps> = {}) {
  const props: CreateWorkspaceDialogProps = {
    open: true,
    onOpenChange: jest.fn(),
    onCreateManaged: jest.fn(async () => workspace),
    onCreateLinked: jest.fn(async () => workspace),
    onCreated: jest.fn(),
    ...overrides,
  };
  return { ...render(<CreateWorkspaceDialog {...props} />), props };
}

describe("CreateWorkspaceDialog", () => {
  test("restores the same directory identity and keeps failures retryable", async () => {
    const restore = jest
      .fn()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(undefined);
    const { props } = renderDialog({
      onExistingWorkspaceId: restore,
      onCreateLinked: jest
        .fn()
        .mockRejectedValue({ existingWorkspaceId: workspace.id }),
      pickFolder: async () => ({
        outcome: "selected",
        intent: {
          id: "33333333-3333-4333-8333-333333333333",
          displayName: "retained-folder",
          displayPath: "…/retained-folder",
          expiresAt: "2026-09-10T01:00:00.000Z",
        },
      }),
    });
    fireEvent.click(screen.getByRole("button", { name: "选择本地文件夹" }));
    await screen.findByText("retained-folder");
    fireEvent.submit(
      screen.getByRole("button", { name: "创建项目" }).closest("form")!,
    );
    await screen.findByText("项目恢复失败，请检查连接后重试。");
    expect(props.onOpenChange).not.toHaveBeenCalledWith(false);
    fireEvent.submit(
      screen.getByRole("button", { name: "创建项目" }).closest("form")!,
    );
    await waitFor(() => expect(props.onOpenChange).toHaveBeenCalledWith(false));
    expect(restore).toHaveBeenLastCalledWith(workspace.id);
    expect(props.onCreated).not.toHaveBeenCalled();
  });
  test("creates a managed workspace when no source folder was selected", async () => {
    const { props } = renderDialog();
    expect(
      screen.getByRole("heading", { name: "创建项目" }),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("项目名称"), {
      target: { value: "  桥梁项目  " },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "创建项目" }).closest("form")!,
    );

    await waitFor(() =>
      expect(props.onCreateManaged).toHaveBeenCalledWith({ name: "桥梁项目" }),
    );
    expect(props.onCreated).toHaveBeenCalledWith(workspace);
    expect(props.onOpenChange).toHaveBeenCalledWith(false);
  });

  test("shows a compact read-only sync policy without adding another field", () => {
    renderDialog();

    expect(screen.getByText("同步规则")).toBeInTheDocument();
    expect(screen.queryByText(/单个文件最多/)).not.toBeVisible();
    fireEvent.click(screen.getByText("同步规则"));
    expect(screen.getByText(/单个文件最多 32 MiB/)).toBeVisible();
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
  });

  test("creates a linked workspace from the selected folder without a workspace name", async () => {
    const onCreateLinked = jest.fn(async () => workspace);
    const pickFolder = jest.fn(async () => ({
      outcome: "selected" as const,
      intent: {
        id: "33333333-3333-4333-8333-333333333333",
        displayName: "bridge-study",
        displayPath: "…/bridge-study",
        expiresAt: "2026-09-10T01:00:00.000Z",
      },
    }));
    renderDialog({ pickFolder, onCreateLinked });
    fireEvent.click(screen.getByRole("button", { name: "选择本地文件夹" }));
    await waitFor(() => expect(pickFolder).toHaveBeenCalledTimes(1));
    expect(screen.getByText("bridge-study")).toBeInTheDocument();
    expect(screen.queryByText("…/bridge-study")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("项目名称")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "选择本地文件夹" }),
    ).not.toBeInTheDocument();
    fireEvent.submit(
      screen.getByRole("button", { name: "创建项目" }).closest("form")!,
    );

    await waitFor(() => expect(onCreateLinked).toHaveBeenCalledTimes(1));
    expect(onCreateLinked).toHaveBeenCalledWith({
      folderIntentId: "33333333-3333-4333-8333-333333333333",
    });
  });

  test("does not call the API when the native picker is cancelled", async () => {
    const onCreateLinked = jest.fn(async () => workspace);
    const pickFolder = jest.fn(async () => ({ outcome: "cancelled" as const }));
    renderDialog({ pickFolder, onCreateLinked });
    fireEvent.click(screen.getByRole("button", { name: "选择本地文件夹" }));

    await waitFor(() => expect(pickFolder).toHaveBeenCalledTimes(1));
    expect(onCreateLinked).not.toHaveBeenCalled();
    expect(
      screen.getByRole("button", { name: "选择本地文件夹" }),
    ).toBeInTheDocument();
  });

  test("keeps the dialog open while the native folder picker owns focus", async () => {
    let resolvePick!: (
      value: Awaited<
        ReturnType<NonNullable<CreateWorkspaceDialogProps["pickFolder"]>>
      >,
    ) => void;
    const pickFolder = jest.fn(
      () =>
        new Promise<
          Awaited<
            ReturnType<NonNullable<CreateWorkspaceDialogProps["pickFolder"]>>
          >
        >((resolve) => {
          resolvePick = resolve;
        }),
    );
    const { props } = renderDialog({ pickFolder });
    fireEvent.click(screen.getByRole("button", { name: "选择本地文件夹" }));
    await screen.findByText("正在打开文件夹选择器…");

    fireEvent.click(document.querySelector('[data-slot="dialog-overlay"]')!);

    expect(props.onOpenChange).not.toHaveBeenCalledWith(false);
    resolvePick({ outcome: "cancelled" });
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "选择本地文件夹" }),
      ).toBeEnabled(),
    );
  });

  test("relinks an existing workspace with the one selected source folder", async () => {
    const onRelink = jest.fn(async () => workspace);
    const pickFolder = jest.fn(async () => ({
      outcome: "selected" as const,
      intent: {
        id: "33333333-3333-4333-8333-333333333333",
        displayName: "replacement-workspace",
        displayPath: "…/replacement-workspace",
        expiresAt: "2026-09-10T01:00:00.000Z",
      },
    }));
    renderDialog({ workspaceToRelink: workspace, pickFolder, onRelink });

    expect(
      screen.getByRole("heading", { name: "重新关联文件夹" }),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("项目名称")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "选择本地文件夹" }));
    await waitFor(() => expect(pickFolder).toHaveBeenCalledTimes(1));
    fireEvent.submit(
      screen.getByRole("button", { name: "重新关联文件夹" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onRelink).toHaveBeenCalledWith({
        workspaceId: workspace.id,
        folderIntentId: "33333333-3333-4333-8333-333333333333",
      }),
    );
  });

  test("coalesces double submit and keeps the form on request failure", async () => {
    let resolve!: (value: typeof workspace) => void;
    const onCreateManaged = jest.fn(
      () =>
        new Promise<typeof workspace>((nextResolve) => (resolve = nextResolve)),
    );
    const { props } = renderDialog({ onCreateManaged });
    fireEvent.change(screen.getByLabelText("项目名称"), {
      target: { value: "桥梁项目" },
    });
    const form = screen
      .getByRole("button", { name: "创建项目" })
      .closest("form")!;
    fireEvent.submit(form);
    fireEvent.submit(form);
    expect(onCreateManaged).toHaveBeenCalledTimes(1);
    resolve(workspace);
    await waitFor(() => expect(props.onOpenChange).toHaveBeenCalledWith(false));
  });
});
