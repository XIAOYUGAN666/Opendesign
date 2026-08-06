import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MermaidDiagram } from "../mermaid-diagram";

// Mock @assistant-ui/react
vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: any) => any) =>
    selector({ message: { status: { type: "complete" } } }),
}));

describe("MermaidDiagram Component", () => {
  it("renders SVG container for valid flowchart mermaid code", () => {
    const code = "graph TD\n  A --> B";
    render(<MermaidDiagram code={code} />);

    const container = screen.getByTestId("mermaid-svg-container");
    expect(container).toBeInTheDocument();
    expect(container.innerHTML).toContain("<svg");
  });

  it("renders fallback for invalid mermaid code", () => {
    const invalidCode = "invalid mermaid code syntax {{{";
    render(<MermaidDiagram code={invalidCode} />);

    const fallback = screen.getByTestId("mermaid-fallback");
    expect(fallback).toBeInTheDocument();
    expect(fallback).toHaveTextContent(invalidCode);
  });
});
