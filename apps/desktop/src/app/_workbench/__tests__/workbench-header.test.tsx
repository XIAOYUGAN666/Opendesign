import { WorkbenchHeader } from "@/app/_workbench/workbench-header";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

describe("WorkbenchHeader", () => {
  test("keeps a 48px Chat band with only the Artifact toggle", () => {
    const { container } = render(
      <WorkbenchHeader
        artifactPaneOpen={false}
        onArtifactPaneOpenChange={() => undefined}
      />,
    );

    expect(container.querySelector("header")).toHaveClass("h-12");
    expect(screen.getByRole("heading", { name: "Chat" })).toBeVisible();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });

  test("delegates the Artifact toggle to WorkbenchPage", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(
      <WorkbenchHeader
        artifactPaneOpen={false}
        onArtifactPaneOpenChange={onChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(onChange).toHaveBeenCalledWith(true);
  });
});
