import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { Alert, AlertDescription, InlineMessage } from "@/components/ui/alert";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Toaster, createToastManager } from "@/components/ui/toast";

const manager = createToastManager();
const auto = { appearance: "bold", autoDismiss: true } as const;
const add = (id: string, type: string, data: object = auto) =>
  act(() => {
    manager.add({ id, title: id, type, data });
  });
const advance = (ms: number) => act(() => jest.advanceTimersByTime(ms));
const alive = (id: string) =>
  expect(
    screen.getByText(id).closest('[data-slot="toast"]'),
  ).not.toHaveAttribute("data-ending-style");
const ended = (id: string) =>
  expect(screen.getByText(id).closest('[data-slot="toast"]')).toHaveAttribute(
    "data-ending-style",
  );

beforeEach(() => {
  jest.useFakeTimers();
  jest.spyOn(document, "hasFocus").mockReturnValue(true);
});
afterEach(() => {
  act(() => manager.close());
  jest.useRealTimers();
  jest.restoreAllMocks();
});

it("positions the global viewport below the shared titlebar with a 16px safe gap", () => {
  render(<Toaster toastManager={manager} />);
  expect(screen.getByRole("region", { name: /notifications/i })).toHaveClass(
    "top-[calc(var(--window-titlebar-height)+var(--ds-space-200))]",
  );
  const foundations = readFileSync(
    join(process.cwd(), "src/styles/foundations.generated.css"),
    "utf8",
  );
  expect(foundations.match(/--ds-space-200:\s*([^;]+)/)?.[1]).toBe("1rem");
});

it.each(["info", "success"])(
  "info_success_auto_dismiss_after_8000ms %s",
  (type) => {
    render(<Toaster toastManager={manager} />);
    fireEvent.focus(window);
    add(type, type);
    advance(7999);
    alive(type);
    advance(1);
    ended(type);
  },
);
it.each(["warning", "error", "loading"])(
  "warning_error_and_loading_do_not_auto_dismiss %s",
  (type) => {
    render(<Toaster toastManager={manager} />);
    fireEvent.focus(window);
    add(type, type);
    advance(60000);
    alive(type);
  },
);
it.each(["hover", "focus"])(
  "hover_or_focus_clears_timer_and_leave_restarts_full_8000ms %s",
  (mode) => {
    render(
      <>
        <button>outside</button>
        <Toaster toastManager={manager} />
      </>,
    );
    fireEvent.focus(window);
    add("notice", "info");
    advance(6000);
    const region = screen.getByRole("region", { name: /notifications/i });
    if (mode === "hover") fireEvent.mouseEnter(region);
    else act(() => region.focus());
    advance(5000);
    alive("notice");
    if (mode === "hover") fireEvent.mouseLeave(region);
    else act(() => screen.getByText("outside").focus());
    advance(7999);
    alive("notice");
    advance(1);
    ended("notice");
  },
);
it("background_stack_item_does_not_expire_early", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("older", "info");
  advance(4000);
  add("newer", "success");
  advance(7999);
  alive("older");
  alive("newer");
  advance(1);
  ended("newer");
  alive("older");
  advance(7999);
  alive("older");
  advance(1);
  ended("older");
});
it("same_operation_id_updates_without_duplicate", () => {
  render(<Toaster toastManager={manager} />);
  add("operation", "loading");
  act(() =>
    manager.update("operation", { title: "done", type: "success", data: auto }),
  );
  expect(screen.getByText("done")).toBeInTheDocument();
  expect(
    document.querySelectorAll('[data-operation-id="operation"]'),
  ).toHaveLength(1);
});
it("toast_remains_accessible_with_modal", () => {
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
  add("notice", "info", { appearance: "default" });
  const region = screen.getByRole("region", { name: /notifications/i });
  expect(region).toBeVisible();
  fireEvent.keyDown(window, { key: "F6" });
  expect(region).toHaveFocus();
  expect(screen.getByRole("button", { name: /close toast/i })).toBeVisible();
});
it("warning_is_not_error_palette", () => {
  render(<Toaster toastManager={manager} />);
  add("warning", "warning");
  const root = screen.getByText("warning").closest('[data-slot="toast"]');
  expect(root).toHaveClass(
    "data-[appearance=bold]:data-[type=warning]:bg-[var(--ds-background-warning-bold)]",
  );
});

it("groups_dismissible_and_bold_flags_and_only_default_has_close", () => {
  render(<Toaster toastManager={manager} />);
  add("bold error", "error", { appearance: "bold" });
  add("default info", "info", { appearance: "default" });
  expect(screen.getByRole("group", { name: "状态通知" })).toContainElement(
    screen.getByText("bold error"),
  );
  expect(screen.getByRole("group", { name: "可关闭通知" })).toContainElement(
    screen.getByText("default info"),
  );
  fireEvent.mouseEnter(screen.getByRole("region", { name: /notifications/i }));
  expect(screen.getAllByRole("button", { name: /close toast/i })).toHaveLength(
    1,
  );
});
it("explicit_auto_dismiss_is_not_implied_by_success", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("important success", "success", { appearance: "bold" });
  advance(60000);
  alive("important success");
});
it("does_not_impose_a_fixed_three_item_limit", () => {
  render(<Toaster toastManager={manager} />);
  for (let i = 0; i < 5; i++)
    add(`item ${i}`, "info", { appearance: "default" });
  for (let i = 0; i < 5; i++)
    expect(
      screen.getByText(`item ${i}`).closest('[data-slot="toast"]'),
    ).not.toHaveAttribute("data-limited");
});

it("alert_exposes_message_variants_and_warning_semantics", () => {
  render(
    <>
      <Alert variant="warning" presentation="section">
        注意
      </Alert>
      <Alert variant="info" presentation="inline">
        说明
      </Alert>
    </>,
  );
  expect(screen.getByText("注意")).toHaveAttribute(
    "data-presentation",
    "section",
  );
  expect(screen.getByText("注意")).toHaveClass("bg-feedback-warning");
  expect(screen.getByText("说明")).toHaveAttribute(
    "data-presentation",
    "inline",
  );
});
it("feedback_renders_no_more_than_two_actions", () => {
  render(<Toaster toastManager={manager} />);
  act(() =>
    manager.add({
      id: "actions",
      title: "actions",
      type: "info",
      data: {
        appearance: "default",
        actions: [
          { children: "one" },
          { children: "two" },
          { children: "three" },
        ],
      },
    }),
  );
  fireEvent.mouseEnter(screen.getByRole("region", { name: /notifications/i }));
  expect(screen.getByRole("button", { name: "one" })).toBeVisible();
  expect(screen.getByRole("button", { name: "two" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "three" })).toBeNull();
});

it("flag_group_uses_collapsed_layers_and_expands_on_hover_or_focus", () => {
  render(<Toaster toastManager={manager} />);
  add("first", "info", { appearance: "default" });
  add("second", "info", { appearance: "default" });
  add("third", "info", { appearance: "default" });
  const group = screen.getByRole("group", { name: "可关闭通知" });
  const viewport = screen.getByRole("region", { name: /notifications/i });
  expect(group).toHaveClass("grid");
  expect(
    screen.getByText("third").closest('[data-slot="toast"]'),
  ).toHaveAttribute("data-stack-position", "front");
  expect(
    screen.getByText("second").closest('[data-slot="toast"]'),
  ).toHaveAttribute("data-stack-position", "second");
  expect(
    screen.getByText("first").closest('[data-slot="toast"]'),
  ).toHaveAttribute("data-stack-position", "background");
  expect(viewport).not.toHaveAttribute("data-expanded");
  fireEvent.mouseEnter(viewport);
  expect(viewport).toHaveAttribute("data-expanded");
  expect(screen.getAllByRole("button", { name: /close toast/i })).toHaveLength(
    1,
  );
  fireEvent.mouseLeave(viewport);
  expect(viewport).not.toHaveAttribute("data-expanded");
  act(() => viewport.focus());
  expect(viewport).toHaveAttribute("data-expanded");
});

it("banner_and_section_have_distinct_foundation_layouts", () => {
  render(
    <>
      <Alert variant="warning" presentation="banner">
        banner
      </Alert>
      <Alert variant="warning" presentation="section">
        section
      </Alert>
    </>,
  );
  expect(screen.getByText("banner")).toHaveClass("rounded-none");
  expect(screen.getByText("section")).toHaveClass(
    "rounded-[var(--ds-radius-large)]",
  );
});

it("inline_message_reveals_context_and_escape_closes", async () => {
  render(
    <InlineMessage title="更多信息" variant="info">
      具体说明
    </InlineMessage>,
  );
  const trigger = screen.getByRole("button", { name: "更多信息" });
  expect(screen.queryByText("具体说明")).not.toBeInTheDocument();
  act(() => trigger.focus());
  fireEvent.click(trigger);
  await act(async () => {
    jest.advanceTimersByTime(50);
  });
  expect(screen.getByText("具体说明")).toBeVisible();
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  fireEvent.keyDown(document.activeElement!, { key: "Escape" });
  await act(async () => {
    jest.advanceTimersByTime(500);
  });
  expect(trigger).toHaveAttribute("aria-expanded", "false");
});

it.each([
  ["false", { appearance: "bold", autoDismiss: false }],
  ["replacement", { appearance: "bold" }],
  ["removed", undefined],
])("disabling_adapter_autodismiss_preserves_same_id_%s", (_label, data) => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("keep", "success");
  advance(4000);
  act(() => manager.update("keep", { data }));
  advance(12000);
  alive("keep");
});

it("disabling_background_autodismiss_stays_persistent_after_promotion", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("older persistent", "info");
  add("newer auto", "info");
  act(() =>
    manager.update("older persistent", {
      data: { appearance: "bold", autoDismiss: false },
    }),
  );
  advance(8000);
  ended("newer auto");
  advance(12000);
  alive("older persistent");
});

it("explicit_custom_timeout_wins_when_autodismiss_is_removed", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("custom", "info");
  advance(1000);
  act(() =>
    manager.update("custom", {
      data: { appearance: "bold", autoDismiss: false },
      timeout: 12000,
    }),
  );
  advance(11999);
  alive("custom");
  advance(1);
  ended("custom");
});

it("new_toast_reusing_an_id_keeps_its_explicit_timeout", () => {
  render(<Toaster toastManager={manager} />);
  fireEvent.focus(window);
  add("reused", "info");
  act(() => {
    manager.close("reused");
    manager.add({ id: "reused", title: "reused", type: "info", timeout: 8000 });
  });
  advance(7999);
  alive("reused");
  advance(1);
  ended("reused");
});

it("expanded_background_overrides_collapsed_visibility_and_second_offset", () => {
  render(<Toaster toastManager={manager} />);
  add("oldest", "info", { appearance: "default" });
  add("middle", "info", { appearance: "default" });
  add("newest", "info", { appearance: "default" });
  const oldest = screen.getByText("oldest").closest('[data-slot="toast"]');
  const middle = screen.getByText("middle").closest('[data-slot="toast"]');
  expect(oldest).toHaveClass(
    "data-expanded:data-[stack-position=background]:visible",
  );
  expect(middle).toHaveClass(
    "data-expanded:data-[stack-position=second]:translate-y-0",
  );
});
it("bold_toast_description_inherits_semantic_foreground", () => {
  render(<Toaster toastManager={manager} />);
  act(() =>
    manager.add({
      title: "error",
      description: "恢复操作",
      type: "error",
      data: { appearance: "bold" },
    }),
  );
  expect(screen.getByText("恢复操作")).toHaveClass(
    "group-data-[appearance=bold]/toast:text-inherit",
  );
});
it("banner_description_inherits_banner_foreground", () => {
  render(
    <Alert presentation="banner" variant="error">
      <AlertDescription>banner details</AlertDescription>
    </Alert>,
  );
  expect(screen.getByText("banner details")).toHaveClass(
    "group-data-[presentation=banner]/alert:text-inherit!",
  );
});

it.each([
  ["success", "success", "inverse"],
  ["error", "danger", "inverse"],
  ["info", "neutral", "inverse"],
  ["loading", "neutral", "inverse"],
  ["warning", "warning", "warning-inverse"],
])(
  "bold %s has legible semantic colors in both themes",
  (type, intent, foreground) => {
    render(<Toaster toastManager={manager} />);
    act(() =>
      manager.add({
        id: type,
        title: type,
        description: "details",
        type,
        data: { appearance: "bold", actions: [{ children: "action" }] },
      }),
    );
    const root = screen.getByText(type).closest('[data-slot="toast"]')!;
    const classes = Array.from(root.classList);
    const prefix = `data-[appearance=bold]:data-[type=${type}]:`;
    const token = (property: string) => {
      const actual = classes.find((name) =>
        name.startsWith(`${prefix}${property}-[var(`),
      );
      expect(actual).toBeDefined();
      return actual!.match(/var\((--ds-[^)]+)\)/)![1];
    };
    const bg = token("bg");
    const fg = token("text");
    expect(bg).toBe(`--ds-background-${intent}-bold`);
    expect(fg).toBe(`--ds-text-${foreground}`);
    const icon = root.querySelector('[data-slot="toast-icon"]')!;
    expect(icon.className).toContain(`var(--ds-icon-${foreground})`);
    expect(icon.className).toContain(
      "group-data-[appearance=bold]/toast:[&_svg]:text-inherit!",
    );
    expect(screen.getByText("details")).toHaveClass(
      "group-data-[appearance=bold]/toast:text-inherit",
    );
    expect(
      screen.getByRole("button", { name: "action", hidden: true }),
    ).toHaveClass(
      "group-data-[appearance=bold]/toast:text-inherit!",
      "group-data-[appearance=bold]/toast:bg-transparent!",
    );
    const css = readFileSync(
      join(process.cwd(), "src/styles/foundations.generated.css"),
      "utf8",
    );
    const values = (name: string) =>
      [
        ...css.matchAll(new RegExp(`${name}:\\s*(#[0-9a-fA-F]{6})\\s*;`, "g")),
      ].map((match) => match[1]);
    const backgrounds = values(bg);
    const foregrounds = values(fg);
    const icons = values(`--ds-icon-${foreground}`);
    expect(backgrounds).toHaveLength(2);
    expect(foregrounds).toHaveLength(2);
    expect(icons).toHaveLength(2);
    const luminance = (hex: string) => {
      const channels = [1, 3, 5]
        .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
        .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
      return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
    };
    for (let theme = 0; theme < 2; theme++) {
      for (const color of [foregrounds[theme], icons[theme]]) {
        const pair = [luminance(backgrounds[theme]), luminance(color)].sort(
          (a, b) => b - a,
        );
        expect((pair[0] + 0.05) / (pair[1] + 0.05)).toBeGreaterThanOrEqual(4.5);
      }
    }
  },
);
