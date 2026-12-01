import { createE2eAgentServerLifecycleClient } from "@/lib/backend/lifecycle/e2e-agent-server-lifecycle";

const uiAccessToken = "e2e-test-access-token";

describe("E2E Agent Server lifecycle seam", () => {
  afterEach(() => {
    jest.useRealTimers();
  });

  test("returns the configured loopback connection without invoking Tauri", async () => {
    const lifecycle = createE2eAgentServerLifecycleClient(
      "http://127.0.0.1:8123",
      uiAccessToken,
    );
    const listener = jest.fn();

    await expect(lifecycle.retry()).resolves.toEqual({
      agentServerUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
      uiAccessToken,
    });
    await expect(lifecycle.getStatus()).resolves.toMatchObject({
      phase: "ready",
    });
    await lifecycle.subscribe(listener);
    expect(listener).toHaveBeenCalledWith(
      expect.objectContaining({ phase: "ready" }),
    );
  });

  test("exposes deterministic starting and ready phases", async () => {
    jest.useFakeTimers();
    const lifecycle = createE2eAgentServerLifecycleClient(
      "http://127.0.0.1:8123",
      uiAccessToken,
      { readinessDelayMs: 500 },
    );

    await expect(lifecycle.getStatus()).resolves.toEqual({
      phase: "starting",
    });
    await jest.advanceTimersByTimeAsync(500);
    await expect(lifecycle.getStatus()).resolves.toMatchObject({
      phase: "ready",
    });
  });

  test.each([
    undefined,
    "",
    "https://127.0.0.1:8123",
    "http://example.com:8123",
    "http://127.0.0.1:8123/path",
  ])("rejects an unsafe E2E endpoint %#", (url) => {
    expect(() =>
      createE2eAgentServerLifecycleClient(url, uiAccessToken),
    ).toThrow("Invalid Agent Server connection");
  });

  test("does not expose process stop in the browser seam", () => {
    const lifecycle = createE2eAgentServerLifecycleClient(
      "http://127.0.0.1:8123",
      uiAccessToken,
    );
    expect("stop" in lifecycle).toBe(false);
  });
});
