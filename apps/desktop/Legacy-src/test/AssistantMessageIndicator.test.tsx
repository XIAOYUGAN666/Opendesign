import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AssistantMessageIndicator } from "@/components/assistant-ui/thread";

describe("AssistantMessageIndicator", () => {
  it("renders a generic processing dot matrix for the assistant waiting indicator", () => {
    render(<AssistantMessageIndicator />);

    const indicator = screen.getByRole("status");

    expect(indicator).toHaveAttribute("data-slot", "dot-matrix");
    expect(indicator).toHaveAttribute("data-state", "loading");
    expect(indicator).toHaveTextContent("助手正在处理");
  });
});
