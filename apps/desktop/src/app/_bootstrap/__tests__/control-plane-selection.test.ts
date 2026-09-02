import { createAgentServerControlPlane } from "@/app/_bootstrap/control-plane-selection";
import type { AgentServerControlPlane } from "@/app/_bootstrap/agent-server-control-plane";

const createStubControlPlane = (): AgentServerControlPlane => ({
  start: async () => ({
    agentServerUrl: "http://127.0.0.1:8123",
    assistantId: "agent",
  }),
  getStatus: async () => ({ phase: "stopped" }),
  stop: async () => undefined,
  subscribe: async () => jest.fn(),
});

const tauriControlPlane = createStubControlPlane();
const e2eControlPlane = createStubControlPlane();

jest.mock("@/app/_bootstrap/agent-server-control-plane", () => ({
  createTauriAgentServerControlPlane: jest.fn(() => tauriControlPlane),
  parseAgentServerConnection: jest.fn((value: unknown) => {
    const connection = value as { agentServerUrl?: unknown };
    if (connection.agentServerUrl !== "http://127.0.0.1:8123") {
      throw new Error("invalid");
    }
    return value;
  }),
}));

describe("createAgentServerControlPlane", () => {
  it("uses Tauri unless both explicit E2E settings are valid", async () => {
    const loadE2EControlPlane = jest.fn(async () => ({
      createE2eAgentServerControlPlane: jest.fn(() => e2eControlPlane),
    }));

    await expect(
      createAgentServerControlPlane({
        e2eEnabled: undefined,
        e2eAgentServerUrl: "http://127.0.0.1:8123",
        loadE2EControlPlane,
      }),
    ).resolves.toBe(tauriControlPlane);

    await expect(
      createAgentServerControlPlane({
        e2eEnabled: "1",
        e2eAgentServerUrl: "https://example.com",
        loadE2EControlPlane,
      }),
    ).resolves.toBe(tauriControlPlane);

    expect(loadE2EControlPlane).not.toHaveBeenCalled();
  });

  it("loads the deterministic control plane only for a validated loopback URL", async () => {
    const createE2eAgentServerControlPlane = jest.fn(() => e2eControlPlane);

    await expect(
      createAgentServerControlPlane({
        e2eEnabled: "1",
        e2eAgentServerUrl: "http://127.0.0.1:8123",
        loadE2EControlPlane: async () => ({ createE2eAgentServerControlPlane }),
      }),
    ).resolves.toBe(e2eControlPlane);

    expect(createE2eAgentServerControlPlane).toHaveBeenCalledWith(
      "http://127.0.0.1:8123",
    );
  });
});
