import { createE2eAgentServerControlPlane } from "@/app/_bootstrap/e2e-agent-server-control-plane";

describe("E2E Agent Server control-plane seam", () => {
  afterEach(() => {
    jest.useRealTimers();
  });

  test("returns the configured loopback connection without invoking Tauri", async () => {
    const controlPlane = createE2eAgentServerControlPlane(
      "http://127.0.0.1:8123",
    );
    const listener = jest.fn();

    await expect(controlPlane.start()).resolves.toEqual({
      agentServerUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
    });
    await expect(controlPlane.getStatus()).resolves.toMatchObject({
      phase: "ready",
    });
    await controlPlane.subscribe(listener);
    expect(listener).toHaveBeenCalledWith(
      expect.objectContaining({ phase: "ready" }),
    );
  });

  test("exposes deterministic starting and ready phases", async () => {
    jest.useFakeTimers();
    const controlPlane = createE2eAgentServerControlPlane(
      "http://127.0.0.1:8123",
      { readinessDelayMs: 500 },
    );

    await expect(controlPlane.getStatus()).resolves.toEqual({
      phase: "starting",
    });
    await jest.advanceTimersByTimeAsync(500);
    await expect(controlPlane.getStatus()).resolves.toMatchObject({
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
    expect(() => createE2eAgentServerControlPlane(url)).toThrow(
      "Invalid Agent Server connection",
    );
  });
});
