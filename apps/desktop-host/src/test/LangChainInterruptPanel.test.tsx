import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LangChainInterruptPanel } from "@/assistant/interrupts/LangChainInterruptPanel";

const mocks = vi.hoisted(() => ({
  submit: vi.fn(),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => ({
    value: { reason: "missing_mcp_server", server: "dlubal-rfem" },
  }),
  useLangChainSubmit: () => mocks.submit,
}));

describe("LangChainInterruptPanel", () => {
  it("submits approve resume command for interrupt", () => {
    render(<LangChainInterruptPanel />);
    fireEvent.click(screen.getByRole("button", { name: "继续" }));
    expect(mocks.submit).toHaveBeenCalledWith(null, {
      command: { resume: { decisions: [{ type: "approve" }] } },
    });
  });

  it("submits reject resume command for interrupt", () => {
    render(<LangChainInterruptPanel />);
    fireEvent.click(screen.getByRole("button", { name: "拒绝" }));
    expect(mocks.submit).toHaveBeenCalledWith(null, {
      command: { resume: { decisions: [{ type: "reject" }] } },
    });
  });
});
