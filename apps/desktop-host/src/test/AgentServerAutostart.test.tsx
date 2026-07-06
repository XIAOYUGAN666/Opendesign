import { render, waitFor } from "@testing-library/react";
import { StrictMode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  startAgentServer: vi.fn(),
}));

vi.mock("@/lib/commands", () => ({
  startAgentServer: mocks.startAgentServer,
}));

describe("AgentServerAutostart", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.clearAllMocks();
  });

  it("starts the local LangGraph agent server once on mount", async () => {
    const { AgentServerAutostart } = await import("@/assistant/AgentServerAutostart");
    mocks.startAgentServer.mockResolvedValueOnce(undefined);

    render(<AgentServerAutostart />);

    await waitFor(() => {
      expect(mocks.startAgentServer).toHaveBeenCalledTimes(1);
    });
  });

  it("suppresses startup failures without rendering UI or retrying", async () => {
    const { AgentServerAutostart } = await import("@/assistant/AgentServerAutostart");
    mocks.startAgentServer.mockRejectedValueOnce(new Error("agent server failed"));

    const { container } = render(<AgentServerAutostart />);

    await waitFor(() => {
      expect(mocks.startAgentServer).toHaveBeenCalledTimes(1);
    });
    expect(container.childElementCount).toBe(0);
  });

  it("does not call startup twice when React StrictMode replays effects", async () => {
    const { AgentServerAutostart } = await import("@/assistant/AgentServerAutostart");
    mocks.startAgentServer.mockResolvedValue(undefined);

    render(
      <StrictMode>
        <AgentServerAutostart />
      </StrictMode>,
    );

    await waitFor(() => {
      expect(mocks.startAgentServer).toHaveBeenCalledTimes(1);
    });
  });
});
