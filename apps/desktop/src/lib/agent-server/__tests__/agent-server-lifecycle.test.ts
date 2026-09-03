jest.mock("@tauri-apps/api/core", () => ({ invoke: jest.fn() }));
jest.mock("@tauri-apps/api/event", () => ({ listen: jest.fn() }));

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import type { EventCallback } from "@tauri-apps/api/event";

import {
  createTauriAgentServerLifecycleClient,
  parseAgentServerConnection,
  parseAgentServerLifecycleSnapshot,
  parseAgentServerPublicError,
} from "@/lib/agent-server/agent-server-lifecycle";

const mockTauri = {
  invoke: jest.mocked(invoke),
  listen: jest.mocked(listen),
};

const connection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent_2-beta",
};

const publicError = {
  category: "readinessTimeout" as const,
  message: "The local Agent Server did not become ready in time.",
  retryable: true,
};

describe("Agent Server lifecycle runtime validation", () => {
  beforeEach(() => {
    mockTauri.invoke.mockReset();
    mockTauri.listen.mockReset();
  });

  test("accepts only the exact lifecycle union emitted by Tauri", () => {
    expect(parseAgentServerLifecycleSnapshot({ phase: "stopped" })).toEqual({
      phase: "stopped",
    });
    expect(
      parseAgentServerLifecycleSnapshot({ phase: "ready", connection }),
    ).toEqual({ phase: "ready", connection });
    expect(
      parseAgentServerLifecycleSnapshot({
        phase: "failed",
        error: publicError,
      }),
    ).toEqual({ phase: "failed", error: publicError });

    for (const value of [
      { phase: "unknown" },
      { phase: "stopped", connection },
      { phase: "ready" },
      null,
      [],
    ]) {
      expect(() => parseAgentServerLifecycleSnapshot(value)).toThrow(
        "Invalid Agent Server lifecycle snapshot",
      );
    }
  });

  test("rejects unsafe connection and public-error payloads", () => {
    expect(() =>
      parseAgentServerConnection({
        ...connection,
        agentServerUrl: "http://example.com:2024",
      }),
    ).toThrow("Invalid Agent Server connection");
    expect(() =>
      parseAgentServerConnection({ ...connection, assistantId: "../agent" }),
    ).toThrow("Invalid Agent Server connection");
    expect(() =>
      parseAgentServerPublicError({ ...publicError, message: "Unsafe\npath" }),
    ).toThrow("Invalid Agent Server public error");
  });

  test("invokes only the three narrow commands and validates their responses", async () => {
    mockTauri.invoke
      .mockResolvedValueOnce(connection)
      .mockResolvedValueOnce({ phase: "ready", connection })
      .mockResolvedValueOnce(undefined);
    const lifecycle = createTauriAgentServerLifecycleClient();

    await expect(lifecycle.start()).resolves.toEqual(connection);
    await expect(lifecycle.getStatus()).resolves.toEqual({
      phase: "ready",
      connection,
    });
    await expect(lifecycle.stop()).resolves.toBeUndefined();
    expect(mockTauri.invoke.mock.calls.map(([command]) => command)).toEqual([
      "start_agent_server",
      "get_agent_server_status",
      "stop_agent_server",
    ]);
  });

  test("sanitizes invalid command failures and lifecycle events", async () => {
    mockTauri.invoke.mockRejectedValueOnce({
      category: "spawnFailed",
      message: "Unsafe",
      retryable: true,
      launcher: { command: "secret" },
    });
    const lifecycle = createTauriAgentServerLifecycleClient();

    await expect(lifecycle.start()).rejects.toEqual({
      category: "spawnFailed",
      message: "The local Agent Server lifecycle returned an invalid response.",
      retryable: true,
    });

    let eventHandler: EventCallback<unknown> | undefined;
    mockTauri.listen.mockImplementation(async (_eventName, handler) => {
      eventHandler = handler;
      return jest.fn();
    });
    const listener = jest.fn();
    await lifecycle.subscribe(listener);
    eventHandler?.({
      event: "opendesign://agent-server-lifecycle",
      id: 1,
      payload: { phase: "ready", connection, command: "secret" },
    });

    expect(listener).toHaveBeenCalledWith({
      phase: "failed",
      error: {
        category: "serverExited",
        message:
          "The local Agent Server lifecycle returned an invalid lifecycle event.",
        retryable: true,
      },
    });
  });
});
