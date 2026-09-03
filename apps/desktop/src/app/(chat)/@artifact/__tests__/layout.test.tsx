import { render, screen } from "@testing-library/react";

import ArtifactLayout from "@/app/(chat)/@artifact/layout";

describe("Artifact slot layout", () => {
  test("provides the Artifact region and preserves its child", () => {
    render(
      <ArtifactLayout>
        <div>Artifact child</div>
      </ArtifactLayout>,
    );

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toContainElement(screen.getByRole("heading", { name: "产物" }));
    expect(screen.getByText("Artifact child")).toBeInTheDocument();
  });
});
