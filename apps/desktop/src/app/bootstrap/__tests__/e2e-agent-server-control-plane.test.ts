import { describe, expect, test, vi } from "vitest";

import { createAgentServerControlPlane } from "@/app/bootstrap/control-plane-selection";
import { createE2eAgentServerControlPlane } from "@/app/bootstrap/e2e-agent-server-control-plane";

describe("E2E Agent Server control-plane seam", () => {
  test("default mode never reads E2E configuration or loads the E2E seam", async () => {
    const readE2EAgentServerUrl = vi.fn(() => "http://127.0.0.1:8123");
    const loadE2EControlPlane = vi.fn();

    await createAgentServerControlPlane(
      "production",
      readE2EAgentServerUrl,
      loadE2EControlPlane,
    );

    expect(readE2EAgentServerUrl).not.toHaveBeenCalled();
    expect(loadE2EControlPlane).not.toHaveBeenCalled();
  });

  test("E2E mode loads the seam and reads its URL", async () => {
    const readE2EAgentServerUrl = vi.fn(() => "http://127.0.0.1:8123");
    const loadE2EControlPlane = vi.fn(async () => ({
      createE2eAgentServerControlPlane,
    }));

    const controlPlane = await createAgentServerControlPlane(
      "e2e",
      readE2EAgentServerUrl,
      loadE2EControlPlane,
    );

    expect(readE2EAgentServerUrl).toHaveBeenCalledOnce();
    expect(loadE2EControlPlane).toHaveBeenCalledOnce();
    await expect(controlPlane.getStatus()).resolves.toMatchObject({
      phase: "ready",
    });
  });

  test("returns the configured loopback connection without invoking Tauri", async () => {
    const controlPlane = createE2eAgentServerControlPlane(
      "http://127.0.0.1:8123",
    );
    const listener = vi.fn();

    await expect(controlPlane.start()).resolves.toEqual({
      agentServerUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
    });
    await expect(controlPlane.getStatus()).resolves.toEqual({
      phase: "ready",
      connection: {
        agentServerUrl: "http://127.0.0.1:8123",
        assistantId: "agent",
      },
    });
    await expect(controlPlane.subscribe(listener)).resolves.toEqual(
      expect.any(Function),
    );
    expect(listener).toHaveBeenCalledWith({
      phase: "ready",
      connection: {
        agentServerUrl: "http://127.0.0.1:8123",
        assistantId: "agent",
      },
    });
    await expect(controlPlane.stop()).resolves.toBeUndefined();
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
