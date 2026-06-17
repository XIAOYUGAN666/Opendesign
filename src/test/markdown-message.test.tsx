import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react-streamdown", () => ({
  StreamdownTextPrimitive: () => <div data-testid="assistant-ui-streamdown" />,
}));

import { MarkdownText } from "../features/chat/assistant-ui/MarkdownText";

describe("MarkdownText", () => {
  it("delegates assistant text rendering to assistant-ui Streamdown primitives", () => {
    render(<MarkdownText />);

    expect(screen.getByTestId("assistant-ui-streamdown")).toBeInTheDocument();
  });
});
