import { render, screen } from "@testing-library/react";
import { CatalogHeader } from "@/features/plugins/components/catalog-header";
const props = {
  kind: "plugin" as const,
  view: "discover" as const,
  search: "",
  category: null,
  onSearch: jest.fn(),
  onViewChange: jest.fn(),
  onKindChange: jest.fn(),
  onCategoryChange: jest.fn(),
  onRefresh: jest.fn(),
  refreshing: false,
  categories: ["Engineering Design"],
};
it("labels the plugin and skill views and has no running filter", () => {
  const { rerender } = render(<CatalogHeader {...props} />);
  expect(screen.getByRole("heading", { name: "插件" })).toBeInTheDocument();
  expect(
    screen.getByText("发现和管理插件与技能，扩展智能体的能力。"),
  ).toBeInTheDocument();
  expect(screen.queryByText("已运行")).not.toBeInTheDocument();
  rerender(<CatalogHeader {...props} kind="skill" />);
  expect(screen.getByRole("heading", { name: "技能" })).toBeInTheDocument();
  expect(
    screen.getByRole("searchbox", { name: "搜索技能" }),
  ).toBeInTheDocument();
});
it("keeps installation in the official directory and does not offer skill upload", () => {
  render(<CatalogHeader {...props} kind="skill" />);
  expect(
    screen.queryByRole("button", { name: "添加" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "刷新市场" })).toBeVisible();
});
