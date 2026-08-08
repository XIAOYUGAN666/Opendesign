import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { WorkbenchLayout } from "@/components/layouts/workbench-layout";

describe("WorkbenchLayout", () => {
  test("preserves header, main, auxiliary pane and bottom dock space order", () => {
    render(
      <WorkbenchLayout
        header={<header aria-label="工作区工具栏" />}
        main={<main aria-label="主工作区内容" />}
        auxiliaryPane={
          <aside aria-label="右侧辅助面板">文档预览</aside>
        }
        bottomDock={<form aria-label="底部停靠区域" />}
      />,
    );

    expect(
      screen.getByRole("banner", { name: "工作区工具栏" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("main", { name: "主工作区内容" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "右侧辅助面板" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("form", { name: "底部停靠区域" }),
    ).toBeInTheDocument();

    const regions = [
      screen.getByRole("banner", { name: "工作区工具栏" }),
      screen.getByRole("main", { name: "主工作区内容" }),
      screen.getByRole("form", { name: "底部停靠区域" }),
      screen.getByRole("complementary", { name: "右侧辅助面板" }),
    ];

    expect(regions[0].compareDocumentPosition(regions[1])).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(regions[1].compareDocumentPosition(regions[2])).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(regions[2].compareDocumentPosition(regions[3])).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });
});
