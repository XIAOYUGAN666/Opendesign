import { act, fireEvent, render, screen } from "@testing-library/react";
import { KnowledgeList } from "@/components/knowledge/catalog/knowledge-list";
import type { KnowledgeBaseSummary } from "@/lib/api-server/knowledge-contract";

beforeAll(() =>
  Object.defineProperty(window, "PointerEvent", {
    value: MouseEvent,
    configurable: true,
  }),
);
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
  onReorder: jest.fn(async () => undefined),
});

test("starts drag only after long press", () => {
  jest.useFakeTimers();
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  const card = screen.getByRole("link", { name: "First" });
  fireEvent.pointerDown(card, { button: 0, clientX: 10, clientY: 10 });
  act(() => jest.advanceTimersByTime(419));
  expect(card).not.toHaveAttribute("data-drag-placeholder");
  act(() => jest.advanceTimersByTime(1));
  expect(card).toHaveAttribute("data-drag-placeholder", "true");
  fireEvent.pointerCancel(card);
  expect(callbacks.onReorder).not.toHaveBeenCalled();
  jest.useRealTimers();
});

test("keyboard reorder sends the complete order and menu does not navigate", async () => {
  const callbacks = actions();
  render(<KnowledgeList bases={bases} manualEnabled {...callbacks} />);
  const card = screen.getByRole("link", { name: "First" });
  fireEvent.keyDown(card, { key: " " });
  fireEvent.keyDown(card, { key: "ArrowRight" });
  await act(async () => fireEvent.keyDown(card, { key: "Enter" }));
  expect(callbacks.onReorder).toHaveBeenCalledWith([bases[1].id, bases[0].id]);
  fireEvent.click(screen.getByRole("button", { name: "First的操作" }));
  fireEvent.click(await screen.findByRole("menuitem", { name: "重命名" }));
  expect(callbacks.onRename).toHaveBeenCalledWith(bases[0].id);
  expect(callbacks.onOpen).not.toHaveBeenCalled();
});

test("keeps manual order when searching", () => {
  jest.useFakeTimers();
  const callbacks = actions();
  render(
    <KnowledgeList
      bases={bases.slice(0, 1)}
      manualEnabled={false}
      {...callbacks}
    />,
  );
  const card = screen.getByRole("link", { name: "First" });
  fireEvent.pointerDown(card, { button: 0 });
  act(() => jest.advanceTimersByTime(500));
  expect(card).not.toHaveAttribute("data-drag-placeholder");
  expect(callbacks.onReorder).not.toHaveBeenCalled();
  jest.useRealTimers();
});
