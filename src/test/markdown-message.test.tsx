import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react-markdown", () => ({
  MarkdownTextPrimitive: () => <div data-testid="assistant-ui-markdown" />,
}));

import { MarkdownText } from "../features/chat/assistant-ui/MarkdownText";

describe("MarkdownText", () => {
  it("delegates assistant text rendering to assistant-ui markdown primitives", () => {
    render(<MarkdownText />);

    expect(screen.getByTestId("assistant-ui-markdown")).toBeInTheDocument();
  });
});
