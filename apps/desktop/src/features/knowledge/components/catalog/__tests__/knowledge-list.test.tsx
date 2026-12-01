import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { KnowledgeList } from "@/features/knowledge/components/catalog/knowledge-list";
import type { KnowledgeBaseSummary } from "@/features/knowledge/knowledge-contract";

const bases: KnowledgeBaseSummary[] = ["First", "Second"].map(
  (name, index) => ({
    id: `11111111-1111-4111-8111-11111111111${index}`,
    name,
    description: null,
    sortOrder: index,
    state: "active",
    documentCount: 2,
    processingCount: 0,
    failedCount: 0,
    createdAt: "2026-11-02T00:00:00Z",
    updatedAt: "2026-11-02T00:00:00Z",
  }),
);
const actions = () => ({
  onOpen: jest.fn(),
  onRename: jest.fn(),
  onDelete: jest.fn(),
  onReorder: jest.fn<Promise<void>, [string[]]>().mockResolvedValue(undefined),
});
beforeAll(() =>
  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    writable: true,
    value: jest.fn(),
  }),
);
beforeEach(() => {
  jest.spyOn(window, "matchMedia").mockReturnValue({
    matches: true,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
  } as unknown as MediaQueryList);
  jest
    .spyOn(HTMLElement.prototype, "getBoundingClientRect")
    .mockImplementation(function (this: HTMLElement) {
      const index = bases.findIndex((base) => base.id === this.dataset.baseId);
      const left = Math.max(0, index) * 320;
      return {
        x: left,
        y: 0,
        left,
        top: 0,
        right: left + 300,
        bottom: 146,
        width: 300,
        height: 146,
        toJSON: () => ({}),
      };
    });
});
afterEach(() => jest.restoreAllMocks());
async function grab() {
  const handle = screen.getByRole("button", { name: "拖动First" });
  handle.focus();
  fireEvent.keyDown(handle, { key: " ", code: "Space" });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  return handle;
}
test("card opens normally while only the independent handle can start sorting", () => {
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  fireEvent.click(screen.getByRole("button", { name: "拖动First" }));
  expect(callbacks.onOpen).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("link", { name: "First" }));
  expect(callbacks.onOpen).toHaveBeenCalledWith(bases[0].id);
});
test("keyboard sorting on the handle persists the complete order once", async () => {
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  await grab();
  fireEvent.keyDown(document, { key: "ArrowRight", code: "ArrowRight" });
  fireEvent.keyDown(document, { key: "Enter", code: "Enter" });
  await waitFor(() =>
    expect(callbacks.onReorder).toHaveBeenCalledWith([
      bases[1].id,
      bases[0].id,
    ]),
  );
  expect(callbacks.onReorder).toHaveBeenCalledTimes(1);
  expect(callbacks.onOpen).not.toHaveBeenCalled();
});
test("Escape cancels handle sorting without persisting or navigating", async () => {
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  await grab();
  fireEvent.keyDown(document, { key: "ArrowRight", code: "ArrowRight" });
  fireEvent.keyDown(document, { key: "Escape", code: "Escape" });
  await waitFor(() =>
    expect(document.querySelector("[data-drag-placeholder]")).toBeNull(),
  );
  expect(callbacks.onReorder).not.toHaveBeenCalled();
  expect(callbacks.onOpen).not.toHaveBeenCalled();
});
test("menu rename does not navigate or begin sorting", async () => {
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  fireEvent.click(screen.getByRole("button", { name: "First的操作" }));
  fireEvent.click(await screen.findByRole("menuitem", { name: "重命名" }));
  expect(callbacks.onRename).toHaveBeenCalledWith(bases[0].id);
  expect(callbacks.onOpen).not.toHaveBeenCalled();
  expect(callbacks.onReorder).not.toHaveBeenCalled();
});
test("automatic sorting and filtered views have no drag handles", () => {
  render(<KnowledgeList bases={bases} manualEnabled={false} {...actions()} />);
  expect(
    screen.queryByRole("button", { name: "拖动First" }),
  ).not.toBeInTheDocument();
});

test.each(["单行标题", "很长的知识库名称".repeat(12)])(
  "keeps an independently reachable more action for %s",
  async (name) => {
    const callbacks = actions();
    render(<KnowledgeList bases={[{ ...bases[0], name }]} {...callbacks} />);
    const menu = screen.getByRole("button", { name: `${name}的操作` });
    menu.focus();
    expect(menu).toHaveFocus();
    expect(menu).not.toHaveClass("opacity-0");
    fireEvent.click(menu);
    fireEvent.click(await screen.findByRole("menuitem", { name: "删除" }));
    expect(callbacks.onDelete).toHaveBeenCalledWith(bases[0].id);
    expect(callbacks.onOpen).not.toHaveBeenCalled();
  },
);
test("failed order persistence restores server order", async () => {
  const callbacks = actions();
  callbacks.onReorder.mockRejectedValue(new Error("Revision conflict"));
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  await grab();
  fireEvent.keyDown(document, { key: "ArrowRight", code: "ArrowRight" });
  fireEvent.keyDown(document, { key: "Enter", code: "Enter" });
  await waitFor(() => expect(callbacks.onReorder).toHaveBeenCalledTimes(1));
  await waitFor(() =>
    expect(document.querySelector("[data-base-id]")).toHaveAttribute(
      "data-base-id",
      bases[0].id,
    ),
  );
});
