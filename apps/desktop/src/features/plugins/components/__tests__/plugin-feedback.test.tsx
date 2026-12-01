import { act, render, waitFor } from "@testing-library/react";
import {
  PluginRuntimeProvider,
  usePluginRuntime,
} from "@/features/plugins/components/plugins/plugin-runtime-provider";
import { usePluginLifecycle } from "@/features/plugins/hooks/use-plugin-lifecycle";
import { toast } from "@/components/ui/toast";
import type { PluginOperationV3 } from "@/features/plugins/view-types";

jest.mock("@/features/plugins/hooks/use-plugin-lifecycle", () => ({
  usePluginLifecycle: jest.fn(),
}));
jest.mock("@/components/ui/toast", () => ({
  toast: { add: jest.fn(), update: jest.fn(), close: jest.fn() },
}));

const operation: PluginOperationV3 = {
  schemaVersion: 3,
  operationId: "host-uninstall-1",
  packageId: "dlubal-rfem",
  kind: "uninstall",
  state: "running",
  stage: "downloading",
  revision: 1,
  canCancel: true,
  cancelRequested: false,
  startedAtMs: 1,
  updatedAtMs: 1,
};
const client = {};
let operations: Record<string, PluginOperationV3>;
beforeEach(() => {
  jest.clearAllMocks();
  operations = {};
  jest.mocked(usePluginLifecycle).mockImplementation(
    () =>
      ({
        client,
        state: { phase: "ready", plugins: [] },
        skillPackages: [],
        operations,
      }) as unknown as ReturnType<typeof usePluginLifecycle>,
  );
});

it("updates the uninstall notification only after a newer receipt and opts confirmed success into auto dismissal", () => {
  operations = { [operation.packageId]: operation };
  const view = render(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  expect(toast.add).toHaveBeenCalledWith(
    expect.objectContaining({
      id: operation.operationId,
      type: "loading",
      timeout: 0,
    }),
  );
  expect(toast.update).not.toHaveBeenCalled();
  operations = {
    [operation.packageId]: { ...operation, state: "succeeded", revision: 2 },
  };
  view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  expect(toast.update).toHaveBeenCalledWith(
    operation.operationId,
    expect.objectContaining({
      type: "success",
      timeout: undefined,
    }),
  );
  operations = { [operation.packageId]: operation };
  view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  expect(toast.update).toHaveBeenCalledTimes(1);
});

it.each(["failed", "cancelled"] as const)(
  "keeps %s operation feedback available until dismissed",
  (state) => {
    operations = { [operation.packageId]: operation };
    const view = render(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
    operations = {
      [operation.packageId]: { ...operation, state, revision: 2 },
    };
    view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
    expect(toast.update).toHaveBeenCalledWith(
      operation.operationId,
      expect.objectContaining({ timeout: 0 }),
    );
  },
);

it("shows a fresh update result once and ignores completed history on mount", () => {
  const completed = {
    ...operation,
    kind: "update",
    state: "succeeded",
  } as const;
  operations = { [completed.packageId]: completed };
  const view = render(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  expect(toast.add).not.toHaveBeenCalled();
  operations = {
    [completed.packageId]: { ...completed, state: "running", revision: 2 },
  };
  view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  operations = { [completed.packageId]: { ...completed, revision: 3 } };
  view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  operations = { [completed.packageId]: { ...completed, revision: 4 } };
  view.rerender(<PluginRuntimeProvider>Catalog</PluginRuntimeProvider>);
  expect(toast.add).toHaveBeenCalledTimes(1);
  expect(toast.add).toHaveBeenCalledWith(
    expect.objectContaining({ title: "更新完成", type: "success" }),
  );
});

it("does not report a quick action success until its owner promise settles", async () => {
  let runtime!: ReturnType<typeof usePluginRuntime>;
  function Consumer() {
    runtime = usePluginRuntime();
    return null;
  }
  render(
    <PluginRuntimeProvider>
      <Consumer />
    </PluginRuntimeProvider>,
  );
  let resolve!: () => void;
  const receipt = new Promise<void>((done) => {
    resolve = done;
  });
  let pending!: Promise<void>;
  act(() => {
    pending = runtime.feedback("卸载技能", () => receipt);
  });
  expect(toast.add).toHaveBeenCalledWith(
    expect.objectContaining({ type: "loading", timeout: 0 }),
  );
  expect(toast.update).not.toHaveBeenCalled();
  await act(async () => {
    resolve();
    await pending;
  });
  await waitFor(() =>
    expect(toast.update).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({
        type: "success",
        timeout: undefined,
      }),
    ),
  );
  expect(jest.mocked(toast.update).mock.calls[0][0]).toBe(
    jest.mocked(toast.add).mock.calls[0][0].id,
  );
});

it("retains a rejected owner action on the same notification without a success", async () => {
  let runtime!: ReturnType<typeof usePluginRuntime>;
  function Consumer() {
    runtime = usePluginRuntime();
    return null;
  }
  render(
    <PluginRuntimeProvider>
      <Consumer />
    </PluginRuntimeProvider>,
  );
  const error = { category: "resultUnknown" };
  await act(async () => {
    await expect(
      runtime.feedback("卸载技能", async () => {
        throw error;
      }),
    ).rejects.toBe(error);
  });
  expect(toast.update).toHaveBeenCalledTimes(1);
  expect(toast.update).toHaveBeenCalledWith(
    jest.mocked(toast.add).mock.calls[0][0].id,
    expect.objectContaining({ type: "error", timeout: 0 }),
  );
});
