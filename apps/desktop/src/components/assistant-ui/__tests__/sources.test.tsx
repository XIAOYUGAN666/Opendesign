import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { Sources } from "@/components/assistant-ui/sources";

describe("Sources Component", () => {
  test("renders source component with favicon, title and external link", () => {
    render(
      <Sources
        type="source"
        id="source-1"
        status={{ type: "complete" }}
        sourceType="url"
        url="https://opendesign.dev/docs"
        title="OpenDesign Docs"
      />,
    );

    const link = screen.getByRole("link", { name: /OpenDesign Docs/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute("href", "https://opendesign.dev/docs");
    expect(link).toHaveAttribute("target", "_blank");
  });

  test("uses domain as fallback title when title is omitted", () => {
    render(
      <Sources
        type="source"
        id="source-2"
        status={{ type: "complete" }}
        sourceType="url"
        url="https://github.com/assistant-ui"
      />,
    );

    expect(screen.getByText("github.com")).toBeInTheDocument();
  });

  test("returns null for non-url source types", () => {
    const { container } = render(
      <Sources
        type="source"
        id="source-3"
        status={{ type: "complete" }}
        sourceType={"document" as any}
        url="https://example.com"
      />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
