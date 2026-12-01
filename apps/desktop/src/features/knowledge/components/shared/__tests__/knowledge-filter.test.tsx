import { fireEvent, render, screen } from "@testing-library/react";
import { KnowledgeFilter } from "@/features/knowledge/components/shared/knowledge-filter";
beforeAll(() =>
  Object.defineProperty(window, "PointerEvent", {
    value: MouseEvent,
    configurable: true,
  }),
);

test("combines multiple types with states", async () => {
  const apply = jest.fn();
  render(
    <KnowledgeFilter
      groups={[
        {
          key: "type",
          label: "类型",
          options: [
            { value: "pdf", label: "PDF", count: 2 },
            { value: "image", label: "图片", count: 1 },
          ],
        },
        {
          key: "status",
          label: "状态",
          options: [{ value: "enabled", label: "已启用", count: 3 }],
        },
      ]}
      value={{}}
      onApply={apply}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "筛选" }));
  fireEvent.click(await screen.findByRole("checkbox", { name: /PDF/ }));
  fireEvent.click(screen.getByRole("checkbox", { name: /图片/ }));
  fireEvent.click(screen.getByRole("checkbox", { name: /已启用/ }));
  expect(apply).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "应用" }));
  expect(apply).toHaveBeenCalledWith({
    type: ["pdf", "image"],
    status: ["enabled"],
  });
});
