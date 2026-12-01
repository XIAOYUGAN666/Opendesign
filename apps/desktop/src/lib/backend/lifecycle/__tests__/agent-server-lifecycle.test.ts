jest.mock("@tauri-apps/api/core", () => ({ invoke: jest.fn() }));
jest.mock("@tauri-apps/api/event", () => ({ listen: jest.fn() }));

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import type { EventCallback } from "@tauri-apps/api/event";

import {
  createTauriAgentServerLifecycleClient,
  parseAgentServerConnection,
  parseAgentServerClientError,
  parseAgentServerLifecycleSnapshot,
  parseAgentServerPublicError,
} from "@/lib/backend/lifecycle/agent-server-lifecycle";

const mockTauri = {
  invoke: jest.mocked(invoke),
  listen: jest.mocked(listen),
};

const connection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
  uiAccessToken: "agent-ui-access-token",
};

const publicError = {
  category: "readinessTimeout" as const,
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
        agentServerUrl: "http://localhost:2024",
      }),
    ).toThrow("Invalid Agent Server connection");
    expect(() =>
      parseAgentServerConnection({
        ...connection,
        assistantId: "other",
      }),
    ).toThrow("Invalid Agent Server connection");
    expect(() =>
      parseAgentServerPublicError({ ...publicError, message: "Unsafe" }),
    ).toThrow("Invalid Agent Server public error");
    expect(() =>
      parseAgentServerPublicError({
        category: "developmentEnvironmentUnavailable",
        retryable: true,
      }),
    ).toThrow("Invalid Agent Server public error");
    expect(() =>
      parseAgentServerPublicError({
        category: "browserAgentServerUnavailable",
        retryable: true,
      }),
    ).toThrow("Invalid Agent Server public error");
  });

  test("accepts browser-only errors only through the frontend client parser", () => {
    expect(
      parseAgentServerClientError({
        category: "browserDevelopmentUnavailable",
        retryable: false,
      }),
    ).toEqual({
      category: "browserDevelopmentUnavailable",
      retryable: false,
    });
    expect(() =>
      parseAgentServerClientError({
        category: "browserAgentServerUnexpectedResponder",
        retryable: false,
      }),
    ).toThrow("Invalid Agent Server client error");
  });

  test("invokes only the two narrow commands and validates their responses", async () => {
    mockTauri.invoke
      .mockResolvedValueOnce(connection)
      .mockResolvedValueOnce({ phase: "ready", connection });
    const lifecycle = createTauriAgentServerLifecycleClient();

    await expect(lifecycle.retry()).resolves.toEqual(connection);
    await expect(lifecycle.getStatus()).resolves.toEqual({
      phase: "ready",
      connection,
    });
    expect(mockTauri.invoke.mock.calls.map(([command]) => command)).toEqual([
      "retry_agent_server",
      "get_agent_server_status",
    ]);
    expect("stop" in lifecycle).toBe(false);
  });

  test("converts malformed command failures and lifecycle events to contractViolation", async () => {
    mockTauri.invoke.mockRejectedValueOnce({
      category: "spawnFailed",
      retryable: true,
      launcher: { command: "secret" },
    });
    const lifecycle = createTauriAgentServerLifecycleClient();

    await expect(lifecycle.retry()).rejects.toEqual({
      category: "contractViolation",
      retryable: true,
    });

    let eventHandler: EventCallback<unknown> | undefined;
    mockTauri.listen.mockImplementation(async (_eventName, handler) => {
      eventHandler = handler;
      return jest.fn();
    });
    const listener = jest.fn();
    await lifecycle.subscribe(listener);
    expect(mockTauri.listen).toHaveBeenCalledWith(
      "agent-server-lifecycle",
      expect.any(Function),
    );
    eventHandler?.({
      event: "agent-server-lifecycle",
      id: 1,
      payload: { phase: "ready", connection, command: "secret" },
    });

    expect(listener).toHaveBeenCalledWith({
      phase: "failed",
      error: {
        category: "contractViolation",
        retryable: true,
      },
    });
  });
});
