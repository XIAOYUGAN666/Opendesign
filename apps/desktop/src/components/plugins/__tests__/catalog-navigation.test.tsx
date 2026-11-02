import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CatalogHeader } from "@/components/plugins/catalog-header";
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
  onUpload: jest.fn(),
  refreshing: false,
  categories: ["Engineering Design"],
};
it("keeps_the_market_title_for_both_types_and_has_no_running_filter", () => {
  const { rerender } = render(<CatalogHeader {...props} />);
  expect(screen.getByRole("heading", { name: "插件" })).toBeInTheDocument();
  expect(
    screen.getByText("发现和管理插件与技能，扩展智能体的能力。"),
  ).toBeInTheDocument();
  expect(screen.queryByText("已运行")).not.toBeInTheDocument();
  rerender(<CatalogHeader {...props} kind="skill" />);
  expect(screen.getByRole("heading", { name: "插件" })).toBeInTheDocument();
  expect(
    screen.getByRole("searchbox", { name: "搜索技能" }),
  ).toBeInTheDocument();
});
it("add_menu_only_exposes_skill_upload", async () => {
  render(<CatalogHeader {...props} />);
  await userEvent.click(screen.getByRole("button", { name: "添加" }));
  await screen.findByRole("menuitem", { name: "上传技能" });
  expect(screen.getAllByRole("menuitem")).toHaveLength(1);
  await userEvent.click(screen.getByRole("menuitem", { name: "上传技能" }));
  expect(props.onUpload).toHaveBeenCalledTimes(1);
});
