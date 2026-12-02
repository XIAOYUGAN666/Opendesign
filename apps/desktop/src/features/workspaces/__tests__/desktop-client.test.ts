import {
  pickWorkspaceFolder,
  parseWorkspaceFolderSelection,
} from "@/features/workspaces/desktop-client";

const intent = {
  id: "11111111-1111-4111-8111-111111111111",
  displayName: "工程资料",
  displayPath: "…/工程资料",
  expiresAt: "2026-09-10T00:00:00.000Z",
};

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
