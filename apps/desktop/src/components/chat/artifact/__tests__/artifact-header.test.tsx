import { render, screen } from "@testing-library/react";

import { ArtifactHeader } from "@/components/chat/artifact/artifact-header";

describe("ArtifactHeader", () => {
  test("renders the Artifact heading inside a header", () => {
    render(<ArtifactHeader />);

    expect(screen.getByRole("banner")).toContainElement(
      screen.getByRole("heading", { name: "产物" }),
    );
    expect(screen.getByRole("banner")).toHaveClass("h-12");
  });
});
