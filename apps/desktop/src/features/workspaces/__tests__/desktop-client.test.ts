import {
  openWorkspaceFolder,
  pickWorkspaceFolder,
  parseWorkspaceFolderSelection,
} from "@/features/workspaces/desktop-client";
import { invoke, isTauri } from "@tauri-apps/api/core";

jest.mock("@tauri-apps/api/core", () => ({
  invoke: jest.fn(),
  isTauri: jest.fn(),
}));

const intent = {
  id: "11111111-1111-4111-8111-111111111111",
  displayName: "工程资料",
  displayPath: "…/工程资料",
  expiresAt: "2026-09-10T00:00:00.000Z",
};

test("opens only a workspace ID and binding version through the native folder command", async () => {
  jest.mocked(isTauri).mockReturnValue(true);
  jest.mocked(invoke).mockResolvedValue(null);
  await expect(openWorkspaceFolder(intent.id, 3)).resolves.toBeUndefined();
  expect(invoke).toHaveBeenCalledWith("open_workspace_folder", {
    workspaceId: intent.id,
    workspaceBindingVersion: 3,
  });
  jest.mocked(invoke).mockClear();
  await expect(openWorkspaceFolder("D:\\workspace", 3)).rejects.toThrow();
  await expect(openWorkspaceFolder(intent.id, 0)).rejects.toThrow();
  expect(invoke).not.toHaveBeenCalled();
  jest.mocked(invoke).mockResolvedValue({ displayPath: "unexpected data" });
  await expect(openWorkspaceFolder(intent.id, 3)).rejects.toThrow();
});

describe("workspace picker contract", () => {
  test("preserves the native project service failure category", async () => {
    await expect(
      pickWorkspaceFolder({
        isTauriRuntime: () => true,
        invokeImpl: async () => {
          throw { category: "apiUnavailable", retryable: true };
        },
      }),
    ).rejects.toMatchObject({ category: "apiUnavailable", retryable: true });
  });

  test("accepts selected and cancelled native results", async () => {
    const invoke = jest.fn(async () => ({ outcome: "selected", intent }));
    await expect(
      pickWorkspaceFolder({ isTauriRuntime: () => true, invokeImpl: invoke }),
    ).resolves.toEqual({ outcome: "selected", intent });
    expect(invoke).toHaveBeenCalledWith("pick_workspace_folder");
    expect(parseWorkspaceFolderSelection({ outcome: "cancelled" })).toEqual({
      outcome: "cancelled",
    });
  });

  test("uses only an injected browser fixture and rejects malformed results", async () => {
    await expect(
      pickWorkspaceFolder({ isTauriRuntime: () => false }),
    ).rejects.toMatchObject({ category: "browserDevelopmentUnavailable" });
    await expect(
      pickWorkspaceFolder({
        isTauriRuntime: () => false,
        browserFixture: async () => ({ outcome: "cancelled" }),
      }),
    ).resolves.toEqual({ outcome: "cancelled" });
    expect(() =>
      parseWorkspaceFolderSelection({
        outcome: "selected",
        intent: { ...intent, displayPath: "C:\\secret" },
      }),
    ).toThrow("Invalid workspace folder selection");
  });
});
