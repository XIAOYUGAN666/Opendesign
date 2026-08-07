import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";

import { AuxiliaryPaneLayout } from "@/components/layouts/auxiliary-pane-layout";

describe("AuxiliaryPaneLayout", () => {
  test("does not render the optional right pane when closed", () => {
    render(
      <AuxiliaryPaneLayout open={false} title="文档预览">
        文档内容
      </AuxiliaryPaneLayout>,
    );

    expect(screen.queryByText("文档内容")).toBeNull();
  });

  test("renders title, toolbar, close action and content when open", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    render(
      <AuxiliaryPaneLayout
        open
        title="文档预览"
        toolbar={<button type="button">复制</button>}
        onClose={onClose}
      >
        文档内容
      </AuxiliaryPaneLayout>,
    );

    expect(
      screen.getByRole("complementary", { name: "文档预览" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "复制" })).toBeInTheDocument();
    expect(screen.getByText("文档内容")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "关闭辅助面板" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
