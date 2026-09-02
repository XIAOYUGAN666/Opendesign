import { render, screen } from "@testing-library/react";

import { ArtifactPane } from "@/features/artifacts/ui/artifact-pane";

describe("ArtifactPane", () => {
  it("renders an explicit empty shell without claiming artifact behavior", () => {
    render(<ArtifactPane />);

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(screen.getByText("相关产物将在这里打开")).toBeInTheDocument();
    expect(
      screen.queryByText(/文件|工具|审批|下载|预览/),
    ).not.toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "产物" })).toBeVisible();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
