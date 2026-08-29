import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

import { App } from "@/app/app";
import type { AgentServerControlPlane } from "@/app/bootstrap/agent-server-control-plane";

function controlPlane(
  status: Awaited<ReturnType<AgentServerControlPlane["getStatus"]>>,
): AgentServerControlPlane {
  return {
    subscribe: vi.fn(async () => () => undefined),
    getStatus: vi.fn(async () => status),
    start: vi.fn(async () => ({
      agentServerUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
    })),
    stop: vi.fn(async () => undefined),
  };
}

describe("App", () => {
  test("renders the Workbench shell while Desktop bootstrap is still booting", () => {
    const pendingStatus = new Promise<never>(() => undefined);
    const fake = controlPlane({ phase: "stopped" });
    vi.mocked(fake.getStatus).mockReturnValue(pendingStatus);

    render(<App controlPlane={fake} />);

    expect(screen.getByRole("main", { name: "工作台" })).toBeInTheDocument();
  });

  test("keeps the Workbench shell rendered when local launcher configuration fails", async () => {
    const fake = controlPlane({
      phase: "failed",
      error: {
        category: "invalidLauncherConfig",
        message: "The local Agent Server launcher configuration is invalid.",
        retryable: false,
      },
    });

    render(<App controlPlane={fake} />);

    expect(screen.getByRole("main", { name: "工作台" })).toBeInTheDocument();
    await waitFor(() => expect(fake.getStatus).toHaveBeenCalledOnce());
    expect(fake.start).not.toHaveBeenCalled();
  });
});
