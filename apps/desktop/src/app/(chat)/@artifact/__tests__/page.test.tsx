import { render, screen } from "@testing-library/react";

import { ArtifactEmpty } from "@/components/chat/artifact/artifact-empty";
import ArtifactPage from "@/app/(chat)/@artifact/page";

jest.mock("@/components/chat/artifact/artifact-empty", () => ({
  ArtifactEmpty: jest.fn(() => <div>Artifact empty</div>),
}));

describe("Artifact slot page", () => {
  test("renders the product empty state directly", () => {
    render(<ArtifactPage />);

    expect(screen.getByText("Artifact empty")).toBeInTheDocument();
    expect(ArtifactEmpty).toHaveBeenCalledTimes(1);
  });
});
