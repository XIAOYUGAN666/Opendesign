import { act, fireEvent, render, screen } from "@testing-library/react";
import { Alert, AlertDescription, InlineMessage } from "@/components/ui/alert";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Toaster, createToastManager } from "@/components/ui/toast";

const manager = createToastManager();
const add = (id: string, options: object = {}) =>
  act(() => {
    manager.add({ id, title: id, ...options });
  });
const advance = (ms: number) => act(() => jest.advanceTimersByTime(ms));

beforeEach(() => {
  jest.useFakeTimers();
  jest.spyOn(document, "hasFocus").mockReturnValue(true);
});
afterEach(async () => {
  await act(async () => manager.close());
  jest.useRealTimers();
  jest.restoreAllMocks();
});

const appearances = ["normal", "success", "info", "warning", "error"] as const;

it.each(appearances)(
  "auto-dismisses the %s appearance after five seconds",
  (appearance) => {
    render(<Toaster toastManager={manager} />);
    fireEvent.focus(window);
    const onClose = jest.fn();
    add("notice", { data: { appearance }, onClose });
    const root = screen.getByText("notice").closest('[data-slot="toast"]');
    expect(root).toHaveAttribute("data-toast-mode", "auto-dismiss");
    expect(root).toHaveAttribute("data-appearance", appearance);
    advance(4999);
    expect(onClose).not.toHaveBeenCalled();
    advance(1);
    expect(onClose).toHaveBeenCalledTimes(1);
  },
);

it.each(appearances)(
  "keeps %s group toasts until dismissed and lets users act",
  async (appearance) => {
    render(<Toaster toastManager={manager} />);
    fireEvent.focus(window);
    const onClose = jest.fn();
    const onAction = jest.fn();
    act(() =>
      manager.addToGroup({
        title: "notice",
        data: { appearance, actions: [{ children: "Retry", onClick: onAction }] },
        onClose,
      }),
    );
    advance(60000);
    expect(onClose).not.toHaveBeenCalled();
    const root = screen.getByText("notice").closest('[data-slot="toast"]');
    expect(root).toHaveAttribute("data-toast-mode", "group");
    expect(root).toHaveAttribute("data-appearance", appearance);
    const expand = screen.queryByRole("button", { name: "展开通知" });
    if (expand) await act(async () => fireEvent.click(expand));
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onAction).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: appearance === "normal" ? "Close toast" : "关闭" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  },
);

it.each(["success", "info", "warning", "error"])(
  "honors an explicit native timeout of zero for %s",
  (type) => {
    render(<Toaster toastManager={manager} />);
    fireEvent.focus(window);
    const onClose = jest.fn();
    add(type, { type, timeout: 0, onClose });
    advance(60000);
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByText(type)).toBeInTheDocument();
  },
);

it.each(["auto-dismiss", "group"] as const)("updates loading in place to %s", (mode) => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  const onClose = jest.fn();
  add("loading", { type: "loading", onClose });
  advance(60000);
  expect(onClose).not.toHaveBeenCalled();
  const root = screen.getByText("loading").closest('[data-slot="toast"]');
  expect(root).toHaveAttribute("data-toast-state", "loading");
  expect(root).not.toHaveAttribute("data-toast-mode");
  act(() =>
    manager.update("loading", {
      title: "done",
      type: "success",
      timeout: mode === "group" ? 0 : undefined,
    }),
  );
  expect(screen.getByText("done").closest('[data-slot="toast"]')).toBe(root);
  expect(root).not.toHaveAttribute("data-toast-state");
  expect(root).toHaveAttribute("data-toast-mode", mode);
  expect(root).toHaveAttribute("data-appearance", "success");
  advance(5000);
  expect(onClose).toHaveBeenCalledTimes(mode === "group" ? 0 : 1);
});

it("honors the caller's custom timeout without substituting an ADS reading timer", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  const onClose = jest.fn();
  add("custom", { timeout: 12000, onClose });
  advance(11999);
  expect(onClose).not.toHaveBeenCalled();
  advance(1);
  expect(onClose).toHaveBeenCalledTimes(1);
});

it.each(["hover", "focus"])(
  "lets Base UI pause and resume its own timer on %s",
  (mode) => {
    render(
      <>
        <button>outside</button>
        <Toaster toastManager={manager} />
      </>,
    );
    fireEvent.focus(window);
    const onClose = jest.fn();
    add("notice", { onClose });
    advance(3000);
    const viewport = screen.getByRole("region", { name: /notifications/i });
    if (mode === "hover") fireEvent.mouseEnter(viewport);
    else act(() => viewport.focus());
    advance(10000);
    expect(onClose).not.toHaveBeenCalled();
    if (mode === "hover") fireEvent.mouseLeave(viewport);
    else act(() => screen.getByText("outside").focus());
    advance(1999);
    expect(onClose).not.toHaveBeenCalled();
    advance(1);
    expect(onClose).toHaveBeenCalledTimes(1);
  },
);

it("uses the official three-visible limit and retains older toasts as inert", () => {
  render(<Toaster toastManager={manager} />);
  for (let index = 0; index < 5; index++) add(`item ${index}`, { timeout: 0 });
  for (let index = 0; index < 2; index++) {
    const root = screen
      .getByText(`item ${index}`)
      .closest('[data-slot="toast"]');
    expect(root).toHaveAttribute("data-limited");
    expect(root).toHaveAttribute("inert");
  }
  for (let index = 2; index < 5; index++) {
    expect(
      screen.getByText(`item ${index}`).closest('[data-slot="toast"]'),
    ).not.toHaveAttribute("data-limited");
  }
});

it("each visible toast can close itself without closing another one", async () => {
  render(<Toaster toastManager={manager} />);
  const middleClosed = jest.fn();
  add("older", { timeout: 0 });
  add("middle", { timeout: 0, onClose: middleClosed });
  add("newer", { timeout: 0 });
  fireEvent.mouseEnter(screen.getByRole("region", { name: /notifications/i }));
  expect(screen.getAllByRole("button", { name: /close toast/i })).toHaveLength(
    3,
  );
  const middle = screen.getByText("middle").closest('[data-slot="toast"]')!;
  fireEvent.click(middle.querySelector('[data-slot="toast-close"]')!);
  expect(middleClosed).toHaveBeenCalledTimes(1);
  for (const id of ["older", "newer"]) {
    expect(
      screen.getByText(id).closest('[data-slot="toast"]'),
    ).not.toHaveAttribute("data-ending-style");
  }
  await act(async () => {});
});

it("updates a stable id through the native manager instead of duplicating the toast", () => {
  render(<Toaster toastManager={manager} />);
  add("operation", { type: "loading" });
  act(() => manager.update("operation", { title: "done", type: "success" }));
  expect(
    document.querySelectorAll('[data-operation-id="operation"]'),
  ).toHaveLength(1);
  expect(screen.getByText("done")).toBeInTheDocument();
});

it("keeps native Promise feedback as one toast throughout loading and completion", async () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  let complete!: (value: string) => void;
  const operation = new Promise<string>((resolve) => {
    complete = resolve;
  });
  let result!: Promise<string>;
  await act(async () => {
    result = manager.promise(operation, {
      loading: "working",
      success: "completed",
      error: "failed",
    });
  });
  advance(60000);
  expect(screen.getByText("working")).toBeInTheDocument();
  await act(async () => {
    complete("receipt");
    await result;
  });
  expect(screen.getByText("completed")).toBeInTheDocument();
  expect(document.querySelectorAll('[data-slot="toast"]')).toHaveLength(1);
});

it("renders at most two real actions and does not invent an empty action", () => {
  render(<Toaster toastManager={manager} />);
  add("actions", {
    data: {
      actions: [
        { children: "one" },
        { children: "two" },
        { children: "three" },
      ],
    },
  });
  fireEvent.mouseEnter(screen.getByRole("region", { name: /notifications/i }));
  expect(screen.getByRole("button", { name: "one" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "two" })).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "three" }),
  ).not.toBeInTheDocument();
  expect(
    document.querySelector('[data-slot="toast-action"]'),
  ).not.toBeInTheDocument();
});

it("preserves the native F6 path while a dialog is open", () => {
  render(
    <>
      <Dialog open>
        <DialogContent>
          <DialogTitle>Modal</DialogTitle>
          <button>modal button</button>
        </DialogContent>
      </Dialog>
      <Toaster toastManager={manager} />
    </>,
  );
  add("notice", { timeout: 0 });
  fireEvent.keyDown(window, { key: "F6" });
  expect(screen.getByRole("region", { name: /notifications/i })).toHaveFocus();
  expect(
    screen.getByRole("button", { name: /close toast/i }),
  ).toBeInTheDocument();
});

it("retains the distinct section, banner and inline message semantics", () => {
  render(
    <>
      <Alert variant="warning" presentation="section">
        section
      </Alert>
      <Alert variant="error" presentation="banner">
        <AlertDescription>banner details</AlertDescription>
      </Alert>
      <Alert variant="info" presentation="inline">
        inline
      </Alert>
    </>,
  );
  expect(screen.getByText("section")).toHaveAttribute(
    "data-presentation",
    "section",
  );
  expect(screen.getByText("section")).toHaveClass("bg-feedback-warning");
  expect(screen.getByText("banner details")).toHaveClass(
    "group-data-[presentation=banner]/alert:text-inherit!",
  );
  expect(screen.getByText("inline")).toHaveAttribute(
    "data-presentation",
    "inline",
  );
});

it("returns contextual-message focus to its trigger when Escape closes it", async () => {
  render(<InlineMessage title="查看原因">保留真实原因</InlineMessage>);
  const trigger = screen.getByRole("button", { name: "查看原因" });
  fireEvent.click(trigger);
  expect(screen.getByText("保留真实原因")).toBeInTheDocument();
  fireEvent.keyDown(document.activeElement!, { key: "Escape" });
  await act(async () => {
    jest.advanceTimersByTime(500);
  });
  expect(trigger).toHaveAttribute("aria-expanded", "false");
});
