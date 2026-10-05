import { render, screen } from "@testing-library/react";

import { ArtifactEmpty } from "@/components/chat/artifact/artifact-empty";

describe("ArtifactEmpty", () => {
  test("uses the generated Empty composition for the placeholder", () => {
    render(<ArtifactEmpty />);

    expect(screen.getByText("尚无产物")).toBeInTheDocument();
    expect(
      screen.getByText("对话产生的文件和可审查结果将在这里显示。"),
    ).toBeInTheDocument();
    expect(document.querySelector('[data-slot="empty"]')).toBeInTheDocument();
  });
});
