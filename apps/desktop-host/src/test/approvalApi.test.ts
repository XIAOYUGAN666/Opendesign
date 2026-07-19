import { describe, expect, it, vi } from "vitest";
import { createApprovalApi } from "@/assistant/approval/approvalApi";

function createClient() {
  return {
    store: {
      getItem: vi.fn(),
      putItem: vi.fn(),
      searchItems: vi.fn(),
      deleteItem: vi.fn(),
    },
    threads: {
      getState: vi.fn(),
      updateState: vi.fn(),
    },
  };
}

describe("approvalApi", () => {
  it("defaults malformed or missing default-mode records to Auto", async () => {
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "not-a-mode" },
    });

    const result = await createApprovalApi(client).getDefaultMode();

    expect(client.store.getItem).toHaveBeenCalledWith(
      ["opendesign", "approval", "settings"],
      "defaults",
    );
    expect(result).toMatchObject({ available: true, mode: "auto" });
  });

  it("writes a connector policy through the official Store namespace", async () => {
    const client = createClient();
    client.store.putItem.mockResolvedValue(undefined);

    await createApprovalApi(client).putToolPolicy(
      { connectorInstanceId: "ci_test", toolName: "run_rfem_script" },
      "always_allow",
    );

    expect(client.store.putItem).toHaveBeenCalledWith(
      ["opendesign", "approval", "tools", "ci_test"],
      "run_rfem_script",
      { schema_version: 1, policy: "always_allow" },
      { index: false },
    );
  });

  it("writes a task mode only through the documented idle state update", async () => {
    const client = createClient();
    client.threads.updateState.mockResolvedValue({});

    await createApprovalApi(client).putTaskMode("thread-1", "manual");

    expect(client.threads.updateState).toHaveBeenCalledWith("thread-1", {
      values: { task_approval_mode: "manual" },
    });
  });

  it("deletes every paged policy for an uninstalled connector", async () => {
    const client = createClient();
    client.store.searchItems
      .mockResolvedValueOnce({
        items: [
          {
            namespace: ["opendesign", "approval", "tools", "ci_test"],
            key: "a",
            value: {},
          },
        ],
      })
      .mockResolvedValueOnce({ items: [] });

    await createApprovalApi(client).deleteConnectorPolicies("ci_test", 1);

    expect(client.store.searchItems).toHaveBeenNthCalledWith(
      1,
      ["opendesign", "approval", "tools", "ci_test"],
      { limit: 1, offset: 0 },
    );
    expect(client.store.deleteItem).toHaveBeenCalledWith(
      ["opendesign", "approval", "tools", "ci_test"],
      "a",
    );
    expect(client.store.searchItems).toHaveBeenNthCalledWith(
      2,
      ["opendesign", "approval", "tools", "ci_test"],
      { limit: 1, offset: 1 },
    );
  });
});
