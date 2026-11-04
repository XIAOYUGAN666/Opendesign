import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { Button } from "@/components/ui/button";
import {
  ButtonGroup,
  ButtonGroupSeparator,
} from "@/components/ui/button-group";
import { Checkbox } from "@/components/ui/checkbox";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Toggle } from "@/components/ui/toggle";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

beforeAll(() => {
  // jsdom lacks PointerEvent, which Base UI dispatches for keyboard activation.
  if (!window.PointerEvent) {
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  }
});

test("selected_and_focus_are_independent", async () => {
  const user = userEvent.setup();
  render(
    <>
      <Toggle defaultPressed>筛选已启用</Toggle>
      <Button>下一步</Button>
    </>,
  );
  const selected = screen.getByRole("button", { name: "筛选已启用" });
  await user.tab();
  expect(selected).toHaveFocus();
  expect(selected).toHaveAttribute("aria-pressed", "true");
  await user.tab();
  expect(screen.getByRole("button", { name: "下一步" })).toHaveFocus();
  expect(selected).toHaveAttribute("aria-pressed", "true");
});

test("mixed_checkbox_exposes_state", async () => {
  const user = userEvent.setup();
  const { rerender } = render(
    <Checkbox aria-label="选择全部构件" indeterminate />,
  );
  const checkbox = screen.getByRole("checkbox", { name: "选择全部构件" });
  expect(checkbox).toHaveAttribute("aria-checked", "mixed");
  expect(
    checkbox.querySelector('[data-slot="checkbox-mixed-icon"]'),
  ).toBeInTheDocument();
  rerender(<Checkbox aria-label="选择全部构件" />);
  await user.tab();
  await user.keyboard(" ");
  expect(checkbox).toHaveAttribute("aria-checked", "true");
});

test.each([
  ["checked", "light"],
  ["checked", "dark"],
  ["indeterminate", "light"],
  ["indeterminate", "dark"],
] as const)(
  "%s_checkbox_pressed_token_pair_keeps_contrast_in_%s",
  (state, theme) => {
    const foundations = readFileSync(
      join(process.cwd(), "src/styles/foundations.generated.css"),
      "utf8",
    );
    const [light, dark] = foundations.split(".dark {");
    const declarations = theme === "light" ? light : dark;
    const tokenColor = (token: string) => {
      const value = declarations.match(
        new RegExp(`${token}:\\s*(#[\\da-f]{6});`, "i"),
      )?.[1];
      if (!value)
        throw new Error(`Missing ${theme} foundation color: ${token}`);
      return value;
    };
    const luminance = (hex: string) => {
      const channels = hex
        .slice(1)
        .match(/../g)!
        .map((channel) => {
          const value = parseInt(channel, 16) / 255;
          return value <= 0.04045
            ? value / 12.92
            : ((value + 0.055) / 1.055) ** 2.4;
        });
      return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
    };
    render(
      <Checkbox
        aria-label="选择构件"
        checked={state === "checked"}
        indeterminate={state === "indeterminate"}
      />,
    );
    const checkbox = screen.getByRole("checkbox", { name: "选择构件" });
    expect(checkbox).toHaveAttribute(
      "aria-checked",
      state === "checked" ? "true" : "mixed",
    );
    const pressedBackground = checkbox.className
      .split(" ")
      .find((utility) => utility.startsWith(`data-${state}:active:bg-[var(`));
    const backgroundToken =
      pressedBackground?.match(/var\((--ds-[\w-]+)\)/)?.[1];
    if (!backgroundToken)
      throw new Error(`Missing ${state} pressed background role`);
    const background = luminance(tokenColor(backgroundToken));
    const glyph = luminance(tokenColor("--ds-icon-inverse"));
    const contrast =
      (Math.max(background, glyph) + 0.05) /
      (Math.min(background, glyph) + 0.05);
    // Non-text selected-state glyphs need 3:1. Task 9 verifies rendered :active CSS.
    expect(contrast).toBeGreaterThanOrEqual(3);
    expect(backgroundToken).toBe("--ds-background-selected-bold-pressed");
    expect(checkbox.className).toContain(
      "active:bg-[var(--ds-background-input-pressed)]",
    );
  },
);

test("icon_button_has_name_and_stable_hit_area", () => {
  const { rerender } = render(
    <Button size="icon" aria-label="添加项目">
      <svg aria-hidden="true" />
    </Button>,
  );
  const button = screen.getByRole("button", { name: "添加项目" });
  const classes = button.className;
  rerender(
    <Button size="icon" aria-label="添加项目" aria-busy disabled>
      <svg aria-hidden="true" data-slot="spinner" />
    </Button>,
  );
  expect(button).toHaveAccessibleName("添加项目");
  expect(button).toHaveAttribute("aria-busy", "true");
  expect(button.className).toBe(classes);
  expect(button).toBeDisabled();
});

test("disabled_does_not_submit", async () => {
  const user = userEvent.setup();
  const submit = jest.fn((event) => event.preventDefault());
  render(
    <form onSubmit={submit}>
      <Button type="submit" disabled>
        保存
      </Button>
      <Button>取消</Button>
    </form>,
  );
  await user.click(screen.getByRole("button", { name: "保存" }));
  await user.tab();
  expect(screen.getByRole("button", { name: "取消" })).toHaveFocus();
  await user.keyboard("{Enter}");
  expect(submit).not.toHaveBeenCalled();
});

test("split_action_and_menu_do_not_both_fire", async () => {
  const user = userEvent.setup();
  const save = jest.fn();
  const saveCopy = jest.fn();
  render(
    <ButtonGroup aria-label="保存操作">
      <Button onClick={save}>保存</Button>
      <ButtonGroupSeparator />
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button size="icon" aria-label="更多保存操作" />}
        />
        <DropdownMenuContent>
          <DropdownMenuGroup>
            <DropdownMenuItem onClick={saveCopy}>另存为</DropdownMenuItem>
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>
    </ButtonGroup>,
  );
  await user.click(screen.getByRole("button", { name: "更多保存操作" }));
  expect(save).not.toHaveBeenCalled();
  await user.click(await screen.findByRole("menuitem", { name: "另存为" }));
  expect(saveCopy).toHaveBeenCalledTimes(1);
  expect(save).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "保存" }));
  expect(save).toHaveBeenCalledTimes(1);
  expect(saveCopy).toHaveBeenCalledTimes(1);
});

test("switch_keyboard_and_disabled_state_remain_owned_by_base_ui", async () => {
  const user = userEvent.setup();
  render(
    <>
      <Switch aria-label="自动保存" />
      <Switch aria-label="锁定设置" disabled />
    </>,
  );
  await user.tab();
  const enabled = screen.getByRole("switch", { name: "自动保存" });
  expect(enabled).toHaveFocus();
  await user.keyboard(" ");
  expect(enabled).toHaveAttribute("aria-checked", "true");
  await user.click(screen.getByRole("switch", { name: "锁定设置" }));
  expect(screen.getByRole("switch", { name: "锁定设置" })).toHaveAttribute(
    "aria-checked",
    "false",
  );
});

test("vertical_toggle_group_moves_focus_without_changing_selection", async () => {
  const user = userEvent.setup();
  render(
    <ToggleGroup
      orientation="vertical"
      defaultValue={["one"]}
      aria-label="视图"
    >
      <ToggleGroupItem value="one">列表</ToggleGroupItem>
      <ToggleGroupItem value="two">网格</ToggleGroupItem>
    </ToggleGroup>,
  );
  await user.tab();
  await user.keyboard("{ArrowDown}");
  expect(screen.getByRole("button", { name: "网格" })).toHaveFocus();
  expect(screen.getByRole("button", { name: "列表" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await user.keyboard(" ");
  expect(screen.getByRole("button", { name: "网格" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});

test("radio_group_keyboard_changes_one_selection", async () => {
  const user = userEvent.setup();
  render(
    <RadioGroup defaultValue="timber" aria-label="材料">
      <RadioGroupItem value="timber" aria-label="木材" />
      <RadioGroupItem value="steel" aria-label="钢材" />
    </RadioGroup>,
  );
  await user.tab();
  await user.keyboard("{ArrowDown}");
  expect(screen.getByRole("radio", { name: "钢材" })).toHaveFocus();
  expect(screen.getByRole("radio", { name: "钢材" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  expect(screen.getByRole("radio", { name: "木材" })).toHaveAttribute(
    "aria-checked",
    "false",
  );
});

test("slider_scalar_and_range_keep_native_keyboard_values", async () => {
  const user = userEvent.setup();
  // Base UI's edge alignment measures travel distance; jsdom has no layout.
  const measure = HTMLElement.prototype.getBoundingClientRect;
  const geometry = jest
    .spyOn(HTMLElement.prototype, "getBoundingClientRect")
    .mockImplementation(function (this: HTMLElement) {
      if (this.hasAttribute("data-base-ui-slider-control"))
        return new DOMRect(0, 0, 200, 40);
      if (this.dataset.slot === "slider-thumb")
        return new DOMRect(0, 0, 16, 16);
      return measure.call(this);
    });
  const { rerender } = render(
    <Slider defaultValue={20} min={0} max={100} step={5} aria-label="透明度" />,
  );
  expect(await screen.findAllByRole("slider")).toHaveLength(1);
  await user.tab();
  await user.keyboard("{ArrowRight}");
  expect(screen.getByRole("slider")).toHaveAttribute("aria-valuenow", "25");
  rerender(
    <Slider
      key="range"
      defaultValue={[20, 80]}
      getAriaLabel={(index) => (index === 0 ? "最小值" : "最大值")}
      aria-label="显示范围"
    />,
  );
  expect(await screen.findAllByRole("slider")).toHaveLength(2);
  expect(screen.getByRole("slider", { name: "最小值" })).toHaveAttribute(
    "aria-valuenow",
    "20",
  );
  expect(screen.getByRole("slider", { name: "最大值" })).toHaveAttribute(
    "aria-valuenow",
    "80",
  );
  geometry.mockRestore();
});
