import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ArtifactPane } from "@/features/artifacts/ui/artifact-pane";

describe("ArtifactPane", () => {
  it("renders an explicit empty shell without claiming artifact behavior", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();

    render(<ArtifactPane onClose={onClose} />);

    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(screen.getByText("相关产物将在这里打开")).toBeInTheDocument();
    expect(
      screen.queryByText(/文件|工具|审批|下载|预览/),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "关闭产物区域" }));
    expect(onClose).toHaveBeenCalledOnce();
  });
});
