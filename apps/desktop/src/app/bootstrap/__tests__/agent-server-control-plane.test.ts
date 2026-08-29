import { beforeEach, describe, expect, test, vi } from "vitest";

const tauri = vi.hoisted(() => ({
  invoke: vi.fn(),
  listen: vi.fn(),
}));

vi.mock("@tauri-apps/api/core", () => ({ invoke: tauri.invoke }));
vi.mock("@tauri-apps/api/event", () => ({ listen: tauri.listen }));

import {
  createTauriAgentServerControlPlane,
  parseAgentServerConnection,
  parseAgentServerLifecycleSnapshot,
  parseAgentServerPublicError,
} from "@/app/bootstrap/agent-server-control-plane";

const connection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent_2-beta",
};

const publicError = {
  category: "readinessTimeout",
  message: "The local Agent Server did not become ready in time.",
  retryable: true,
};

describe("Agent Server control-plane runtime validation", () => {
  beforeEach(() => {
    tauri.invoke.mockReset();
    tauri.listen.mockReset();
  });

  test("accepts the exact lifecycle union emitted by Tauri", () => {
    expect(parseAgentServerLifecycleSnapshot({ phase: "stopped" })).toEqual({
      phase: "stopped",
    });
    expect(parseAgentServerLifecycleSnapshot({ phase: "starting" })).toEqual({
      phase: "starting",
    });
    expect(
      parseAgentServerLifecycleSnapshot({ phase: "waitingForReadiness" }),
    ).toEqual({ phase: "waitingForReadiness" });
    expect(
      parseAgentServerLifecycleSnapshot({ phase: "ready", connection }),
    ).toEqual({ phase: "ready", connection });
    expect(
      parseAgentServerLifecycleSnapshot({
        phase: "failed",
        error: publicError,
      }),
    ).toEqual({ phase: "failed", error: publicError });
  });

  test("accepts an explicit default HTTP port emitted by a valid launcher", () => {
    expect(
      parseAgentServerConnection({
        agentServerUrl: "http://localhost:80",
        assistantId: "agent",
      }),
    ).toEqual({
      agentServerUrl: "http://localhost:80",
      assistantId: "agent",
    });
  });

  test.each([
    { phase: "unknown" },
    { phase: "stopped", connection },
    { phase: "ready" },
    { phase: "ready", connection, launcher: { command: "secret" } },
    { phase: "failed", error: publicError, processId: 42 },
    null,
    [],
  ])("rejects malformed lifecycle payload %#", (value) => {
    expect(() => parseAgentServerLifecycleSnapshot(value)).toThrow(
      "Invalid Agent Server lifecycle snapshot",
    );
  });

  test.each([
    { ...connection, agentServerUrl: "https://127.0.0.1:2024" },
    { ...connection, agentServerUrl: "http://example.com:2024" },
    { ...connection, agentServerUrl: "http://0.0.0.0:2024" },
    { ...connection, agentServerUrl: "http://[::1]:2024" },
    { ...connection, agentServerUrl: "http://localhost" },
    { ...connection, agentServerUrl: "http://localhost:2024/path" },
    { ...connection, agentServerUrl: "http://user@localhost:2024" },
    { ...connection, assistantId: "" },
    { ...connection, assistantId: "agent.name" },
    { ...connection, assistantId: "../agent" },
    { ...connection, assistantId: "a".repeat(129) },
    { ...connection, launcher: { command: "uv run" } },
  ])("rejects unsafe connection payload %#", (value) => {
    expect(() => parseAgentServerConnection(value)).toThrow(
      "Invalid Agent Server connection",
    );
  });

  test.each([
    { ...publicError, category: "unknown" },
    { ...publicError, retryable: "true" },
    { ...publicError, message: "" },
    { ...publicError, message: "Unsafe\nlocal path" },
    { ...publicError, launcher: { command: "uv run", cwd: "D:/secret" } },
    {
      category: "spawnFailed",
      message: { public: "safe", launcher: { command: "secret" } },
      retryable: true,
    },
  ])("rejects unknown or nested public error payload %#", (value) => {
    expect(() => parseAgentServerPublicError(value)).toThrow(
      "Invalid Agent Server public error",
    );
  });

  test.each([
    "invalidLauncherConfig",
    "spawnFailed",
    "readinessTimeout",
    "serverExited",
    "shutdownFailed",
  ] as const)("accepts the real Tauri error category %s", (category) => {
    expect(parseAgentServerPublicError({ ...publicError, category })).toEqual({
      ...publicError,
      category,
    });
  });

  test("validates every command response and invokes only the three narrow commands", async () => {
    tauri.invoke
      .mockResolvedValueOnce(connection)
      .mockResolvedValueOnce({ phase: "ready", connection })
      .mockResolvedValueOnce(undefined);
    const controlPlane = createTauriAgentServerControlPlane();

    await expect(controlPlane.start()).resolves.toEqual(connection);
    await expect(controlPlane.getStatus()).resolves.toEqual({
      phase: "ready",
      connection,
    });
    await expect(controlPlane.stop()).resolves.toBeUndefined();
    expect(tauri.invoke.mock.calls.map(([command]) => command)).toEqual([
      "start_agent_server",
      "get_agent_server_status",
      "stop_agent_server",
    ]);
  });

  test("preserves a valid typed rejection and sanitizes an invalid rejection", async () => {
    tauri.invoke
      .mockRejectedValueOnce({
        category: "invalidLauncherConfig",
        message: "The local Agent Server launcher configuration is invalid.",
        retryable: false,
      })
      .mockRejectedValueOnce({
        category: "spawnFailed",
        message: "Unsafe",
        retryable: true,
        launcher: { command: "uv run", cwd: "D:/secret" },
      });
    const controlPlane = createTauriAgentServerControlPlane();

    await expect(controlPlane.start()).rejects.toEqual({
      category: "invalidLauncherConfig",
      message: "The local Agent Server launcher configuration is invalid.",
      retryable: false,
    });
    await expect(controlPlane.start()).rejects.toEqual({
      category: "spawnFailed",
      message:
        "The local Agent Server control plane returned an invalid response.",
      retryable: true,
    });
  });

  test("maps malformed command successes to safe operation-specific errors", async () => {
    tauri.invoke
      .mockResolvedValueOnce({ ...connection, command: "secret" })
      .mockResolvedValueOnce({ phase: "launching" })
      .mockResolvedValueOnce({ stopped: true });
    const controlPlane = createTauriAgentServerControlPlane();

    await expect(controlPlane.start()).rejects.toMatchObject({
      category: "spawnFailed",
    });
    await expect(controlPlane.getStatus()).rejects.toMatchObject({
      category: "serverExited",
    });
    await expect(controlPlane.stop()).rejects.toMatchObject({
      category: "shutdownFailed",
    });
  });

  test("validates lifecycle event payloads before notifying React", async () => {
    const unlisten = vi.fn();
    let eventHandler: ((event: { payload: unknown }) => void) | undefined;
    tauri.listen.mockImplementation(
      async (_eventName: string, handler: typeof eventHandler) => {
        eventHandler = handler;
        return unlisten;
      },
    );
    const listener = vi.fn();
    const controlPlane = createTauriAgentServerControlPlane();

    await expect(controlPlane.subscribe(listener)).resolves.toBe(unlisten);
    expect(tauri.listen).toHaveBeenCalledWith(
      "opendesign://agent-server-lifecycle",
      expect.any(Function),
    );

    eventHandler?.({ payload: { phase: "ready", connection } });
    eventHandler?.({
      payload: {
        phase: "failed",
        error: publicError,
        launcher: { command: "secret" },
      },
    });

    expect(listener).toHaveBeenNthCalledWith(1, {
      phase: "ready",
      connection,
    });
    expect(listener).toHaveBeenNthCalledWith(2, {
      phase: "failed",
      error: {
        category: "serverExited",
        message:
          "The local Agent Server control plane returned an invalid lifecycle event.",
        retryable: true,
      },
    });
  });

  test("sanitizes a rejected lifecycle subscription", async () => {
    tauri.listen.mockRejectedValue({
      message: "Unsafe listen failure",
      launcher: { command: "secret" },
    });
    const controlPlane = createTauriAgentServerControlPlane();

    await expect(controlPlane.subscribe(vi.fn())).rejects.toEqual({
      category: "serverExited",
      message:
        "The local Agent Server control plane returned an invalid response.",
      retryable: true,
    });
  });
});
