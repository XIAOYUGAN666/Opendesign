jest.mock("@tauri-apps/api/core", () => ({
  invoke: jest.fn(),
  isTauri: jest.fn(),
}));
jest.mock("@tauri-apps/api/event", () => ({ listen: jest.fn() }));

import { invoke } from "@tauri-apps/api/core";

import {
  createAgentServerLifecycleClient,
  type AgentServerLifecycleClient,
} from "@/lib/backend/lifecycle/agent-server-lifecycle";

const mockInvoke = jest.mocked(invoke);

const createStubLifecycleClient = (): AgentServerLifecycleClient => ({
  retry: async () => ({
    agentServerUrl: "http://127.0.0.1:8123",
    assistantId: "agent",
    uiAccessToken: "agent-ui-access-token",
  }),
  getStatus: async () => ({ phase: "stopped" }),
  subscribe: async () => jest.fn(),
});

const createBrowserModule = (client: AgentServerLifecycleClient) => ({
  createBrowserAgentServerLifecycleClient: jest.fn(() => client),
  createBrowserDevelopmentUnavailableLifecycleClient: jest.fn(() => client),
});

describe("createAgentServerLifecycleClient", () => {
  beforeEach(() => mockInvoke.mockReset());

  it("always prioritizes Tauri over every browser-only lifecycle seam", async () => {
    const loadE2eClient = jest.fn();
    const loadBrowserClient = jest.fn();
    mockInvoke.mockResolvedValue({
      phase: "ready",
      connection: {
        agentServerUrl: "http://127.0.0.1:8123",
        assistantId: "agent",
        uiAccessToken: "agent-ui-access-token",
      },
    });

    const lifecycle = await createAgentServerLifecycleClient({
      e2eEnabled: "1",
      e2eAgentServerUrl: "http://127.0.0.1:8123",
      e2eAgentServerToken: "e2e-test-access-token",
      browserDevelopmentEnabled: "1",
      browserAgentServerUrl: "http://127.0.0.1:2024",
      browserAgentServerToken: "browser-test-access-token",
      nodeEnvironment: "development",
      isTauriRuntime: () => true,
      loadE2eClient,
      loadBrowserClient,
    });
    await lifecycle.getStatus();

    expect(mockInvoke).toHaveBeenCalledWith("get_agent_server_status");
    expect(loadE2eClient).not.toHaveBeenCalled();
    expect(loadBrowserClient).not.toHaveBeenCalled();
  });

  it("uses the deterministic E2E seam before browser development mode", async () => {
    const e2eClient = createStubLifecycleClient();
    const createE2eAgentServerLifecycleClient = jest.fn(() => e2eClient);
    const browserModule = createBrowserModule(createStubLifecycleClient());

    await expect(
      createAgentServerLifecycleClient({
        e2eEnabled: "1",
        e2eAgentServerUrl: "http://127.0.0.1:8123",
        e2eAgentServerToken: "e2e-test-access-token",
        browserDevelopmentEnabled: "1",
        browserAgentServerUrl: "http://127.0.0.1:2024",
        browserAgentServerToken: "browser-test-access-token",
        nodeEnvironment: "development",
        isTauriRuntime: () => false,
        loadE2eClient: async () => ({ createE2eAgentServerLifecycleClient }),
        loadBrowserClient: async () => browserModule,
      }),
    ).resolves.toBe(e2eClient);

    expect(createE2eAgentServerLifecycleClient).toHaveBeenCalledWith(
      "http://127.0.0.1:8123",
      "e2e-test-access-token",
    );
    expect(
      browserModule.createBrowserAgentServerLifecycleClient,
    ).not.toHaveBeenCalled();
  });

  it("uses browser development mode only for development and a strict loopback URL", async () => {
    const browserClient = createStubLifecycleClient();
    const browserModule = createBrowserModule(browserClient);

    await expect(
      createAgentServerLifecycleClient({
        e2eEnabled: undefined,
        e2eAgentServerUrl: undefined,
        browserDevelopmentEnabled: "1",
        browserAgentServerUrl: "http://127.0.0.1:2024",
        browserAgentServerToken: "browser-test-access-token",
        nodeEnvironment: "development",
        isTauriRuntime: () => false,
        loadBrowserClient: async () => browserModule,
      }),
    ).resolves.toBe(browserClient);

    expect(
      browserModule.createBrowserAgentServerLifecycleClient,
    ).toHaveBeenCalledWith(
      "http://127.0.0.1:2024",
      "browser-test-access-token",
    );
  });

  it("reports browser development unavailable without invoking Tauri in ordinary browsers", async () => {
    const unavailableClient = createStubLifecycleClient();
    const browserModule = createBrowserModule(unavailableClient);

    await expect(
      createAgentServerLifecycleClient({
        e2eEnabled: undefined,
        e2eAgentServerUrl: undefined,
        browserDevelopmentEnabled: "1",
        browserAgentServerUrl: "https://example.com",
        nodeEnvironment: "development",
        isTauriRuntime: () => false,
        loadBrowserClient: async () => browserModule,
      }),
    ).resolves.toBe(unavailableClient);

    expect(
      browserModule.createBrowserDevelopmentUnavailableLifecycleClient,
    ).toHaveBeenCalledTimes(1);
    expect(
      browserModule.createBrowserAgentServerLifecycleClient,
    ).not.toHaveBeenCalled();
    expect(mockInvoke).not.toHaveBeenCalled();
  });

  it("fails closed when a browser seam has no explicit access token", async () => {
    const unavailableClient = createStubLifecycleClient();
    const browserModule = createBrowserModule(unavailableClient);

    await expect(
      createAgentServerLifecycleClient({
        e2eEnabled: undefined,
        e2eAgentServerUrl: undefined,
        browserDevelopmentEnabled: "1",
        browserAgentServerUrl: "http://127.0.0.1:2024",
        browserAgentServerToken: undefined,
        nodeEnvironment: "development",
        isTauriRuntime: () => false,
        loadBrowserClient: async () => browserModule,
      }),
    ).resolves.toBe(unavailableClient);

    expect(
      browserModule.createBrowserDevelopmentUnavailableLifecycleClient,
    ).toHaveBeenCalledTimes(1);
    expect(
      browserModule.createBrowserAgentServerLifecycleClient,
    ).not.toHaveBeenCalled();
  });
});
