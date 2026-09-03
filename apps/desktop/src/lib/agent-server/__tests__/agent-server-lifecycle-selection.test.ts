jest.mock("@tauri-apps/api/core", () => ({ invoke: jest.fn() }));
jest.mock("@tauri-apps/api/event", () => ({ listen: jest.fn() }));

import { invoke } from "@tauri-apps/api/core";

import {
  createAgentServerLifecycleClient,
  type AgentServerLifecycleClient,
} from "@/lib/agent-server/agent-server-lifecycle";

const mockInvoke = jest.mocked(invoke);

const createStubLifecycleClient = (): AgentServerLifecycleClient => ({
  start: async () => ({
    agentServerUrl: "http://127.0.0.1:8123",
    assistantId: "agent",
  }),
  getStatus: async () => ({ phase: "stopped" }),
  stop: async () => undefined,
  subscribe: async () => jest.fn(),
});

describe("createAgentServerLifecycleClient", () => {
  beforeEach(() => mockInvoke.mockReset());

  it("uses Tauri unless both explicit E2E settings are valid", async () => {
    const loadE2eClient = jest.fn(async () => ({
      createE2eAgentServerLifecycleClient: jest.fn(() =>
        createStubLifecycleClient(),
      ),
    }));
    mockInvoke.mockResolvedValue({
      phase: "ready",
      connection: {
        agentServerUrl: "http://127.0.0.1:8123",
        assistantId: "agent",
      },
    });

    const lifecycle = await createAgentServerLifecycleClient({
      e2eEnabled: undefined,
      e2eAgentServerUrl: "http://127.0.0.1:8123",
      loadE2eClient,
    });
    await lifecycle.getStatus();

    expect(mockInvoke).toHaveBeenCalledWith("get_agent_server_status");
    expect(loadE2eClient).not.toHaveBeenCalled();

    await createAgentServerLifecycleClient({
      e2eEnabled: "1",
      e2eAgentServerUrl: "https://example.com",
      loadE2eClient,
    });
    expect(loadE2eClient).not.toHaveBeenCalled();
  });

  it("loads the deterministic lifecycle seam only for a validated loopback URL", async () => {
    const e2eClient = createStubLifecycleClient();
    const createE2eAgentServerLifecycleClient = jest.fn(() => e2eClient);

    await expect(
      createAgentServerLifecycleClient({
        e2eEnabled: "1",
        e2eAgentServerUrl: "http://127.0.0.1:8123",
        loadE2eClient: async () => ({ createE2eAgentServerLifecycleClient }),
      }),
    ).resolves.toBe(e2eClient);

    expect(createE2eAgentServerLifecycleClient).toHaveBeenCalledWith(
      "http://127.0.0.1:8123",
    );
  });
});
