import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ComposerToolBar } from "@/tools/ComposerToolBar";

describe("ComposerToolBar", () => {
  it("renders an empty toolbar surface for assistant-ui composer controls", () => {
    render(<ComposerToolBar />);

    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(
      document.querySelector('[data-slot="composer-tool-bar"]'),
    ).toBeInTheDocument();
  });
});
