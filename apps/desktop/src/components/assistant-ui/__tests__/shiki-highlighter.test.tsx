import { screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { SyntaxHighlighter } from "@/components/assistant-ui/shiki-highlighter";
import { renderWithRuntime } from "@/testing/render-with-runtime";

describe("SyntaxHighlighter Component", () => {
  test("renders code block with syntax highlighter", () => {
    const code = 'const msg = "Hello OpenDesign";';
    renderWithRuntime(<SyntaxHighlighter language="typescript" code={code} />);

    const container = screen.getByTestId("shiki-container");
    expect(container).toBeInTheDocument();
    expect(container).toHaveTextContent("typescript");
  });
});
