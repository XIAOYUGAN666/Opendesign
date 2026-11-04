import * as React from "react";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  Field,
  FieldDescription,
  FieldError,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { InputGroup, InputGroupInput } from "@/components/ui/input-group";
import { compile } from "tailwindcss";
import { Textarea } from "@/components/ui/textarea";
import { Calendar } from "@/components/ui/calendar";
import { DatePicker } from "@/components/ui/date-picker";
import {
  Combobox,
  ComboboxChips,
  ComboboxChip,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxList,
} from "@/components/ui/combobox";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

test("field_label_error_and_help_are_associated", () => {
  render(
    <Field data-invalid>
      <FieldLabel htmlFor="name">名称</FieldLabel>
      <Input id="name" aria-invalid aria-describedby="help error" required />
      <FieldDescription id="help">说明</FieldDescription>
      <FieldError id="error">必填</FieldError>
    </Field>,
  );
  const input = screen.getByRole("textbox", { name: "名称" });
  expect(input).toHaveAccessibleDescription("说明 必填");
  expect(input).toBeRequired();
  expect(input).toHaveAttribute("aria-invalid", "true");
});

test("readonly_and_disabled_are_distinct", () => {
  render(
    <>
      <Input aria-label="只读" readOnly defaultValue="已有" />
      <Textarea aria-label="禁用" disabled />
    </>,
  );
  expect(screen.getByLabelText("只读")).toHaveAttribute("readonly");
  expect(screen.getByLabelText("只读")).not.toBeDisabled();
  expect(screen.getByLabelText("禁用")).toBeDisabled();
});

test("mixed_chinese_input_keeps_composition_events", () => {
  const start = jest.fn(),
    end = jest.fn(),
    change = jest.fn();
  render(
    <Input
      aria-label="输入"
      onCompositionStart={start}
      onCompositionEnd={end}
      onChange={change}
    />,
  );
  const input = screen.getByLabelText("输入");
  fireEvent.compositionStart(input);
  fireEvent.change(input, { target: { value: "木structure" } });
  fireEvent.compositionEnd(input, { data: "木" });
  expect(start).toHaveBeenCalledTimes(1);
  expect(end).toHaveBeenCalledTimes(1);
  expect(change).toHaveBeenCalledTimes(1);
  expect(input).toHaveValue("木structure");
});

test("select_in_dialog_retains_portal_and_focus", async () => {
  const user = userEvent.setup();
  render(
    <Dialog defaultOpen>
      <DialogContent>
        <DialogTitle>选择</DialogTitle>
        <Select>
          <SelectTrigger aria-label="材料">
            <SelectValue placeholder="请选择" />
          </SelectTrigger>
          <SelectContent>
            <SelectGroup>
              <SelectItem value="wood">木材</SelectItem>
            </SelectGroup>
          </SelectContent>
        </Select>
      </DialogContent>
    </Dialog>,
  );
  const trigger = screen.getByRole("combobox", { name: "材料" });
  await user.click(trigger);
  const option = await screen.findByRole("option", { name: "木材" });
  expect(option.closest('[data-slot="select-content"]')).toHaveAttribute(
    "data-align-trigger",
    "false",
  );
  await user.keyboard("{Escape}");
  await waitFor(() => expect(trigger).toHaveFocus());
});

test("calendar_keyboard_and_unavailable_date", async () => {
  const user = userEvent.setup();
  const selected = jest.fn();
  render(
    <Calendar
      mode="single"
      month={new Date(2026, 10, 1)}
      selected={new Date(2026, 10, 10)}
      onSelect={selected}
      disabled={new Date(2026, 10, 11)}
    />,
  );
  const disabled = document.querySelector(
    `[data-day="${new Date(2026, 10, 11).toLocaleDateString()}"]`,
  ) as HTMLButtonElement;
  expect(disabled).toBeDisabled();
  const chosen = document.querySelector(
    `[data-day="${new Date(2026, 10, 10).toLocaleDateString()}"]`,
  ) as HTMLButtonElement;
  act(() => chosen.focus());
  await user.keyboard("{ArrowRight}");
  expect(document.activeElement).not.toBe(disabled);
  await user.keyboard("{Enter}");
  expect(selected).toHaveBeenCalled();
});

test("combobox_empty_and_invalid_value", async () => {
  const user = userEvent.setup();
  render(
    <Combobox items={[]}>
      <ComboboxInput aria-label="搜索材料" aria-invalid="true" />
      <ComboboxContent>
        <ComboboxEmpty>没有结果</ComboboxEmpty>
        <ComboboxList />
      </ComboboxContent>
    </Combobox>,
  );
  const input = screen.getByRole("combobox", { name: "搜索材料" });
  expect(input).toHaveAttribute("aria-invalid", "true");
  await user.click(input);
  expect(await screen.findByText("没有结果")).toBeInTheDocument();
});

test("date_picker_uses_caller_format_and_unavailable_dates", async () => {
  const user = userEvent.setup();
  const onValueChange = jest.fn();
  render(
    <DatePicker
      aria-label="选择日期"
      value={new Date(2026, 10, 10)}
      onValueChange={onValueChange}
      formatDate={(date) => `自定义 ${date.getDate()}`}
      placeholder="请选择"
      calendarProps={{
        month: new Date(2026, 10, 1),
        disabled: new Date(2026, 10, 11),
      }}
    />,
  );
  expect(screen.getByRole("button", { name: "选择日期" })).toHaveTextContent(
    "自定义 10",
  );
  await user.click(screen.getByRole("button", { name: "选择日期" }));
  const unavailable = document.querySelector(
    `[data-day="${new Date(2026, 10, 11).toLocaleDateString()}"]`,
  ) as HTMLButtonElement;
  expect(unavailable).toBeDisabled();
});

test("focus_outline_classes_compile_to_a_solid_independent_focus_indicator", async () => {
  const { container } = render(
    <>
      <Input aria-label="输入" aria-invalid />
      <Textarea aria-label="文本" aria-invalid />
      <Select>
        <SelectTrigger aria-label="选择" aria-invalid>
          <SelectValue />
        </SelectTrigger>
      </Select>
      <InputGroup>
        <InputGroupInput aria-label="组合输入" aria-invalid />
      </InputGroup>
      <Combobox multiple defaultValue={["木材"]}>
        <ComboboxChips>
          <ComboboxChip>木材</ComboboxChip>
        </ComboboxChips>
      </Combobox>
    </>,
  );
  const focusClass = "focus-visible:outline-solid";
  for (const name of ["输入", "文本", "选择"]) {
    expect(screen.getByLabelText(name)).toHaveClass(focusClass);
  }
  const groupClass =
    "has-[[data-slot=input-group-control]:focus-visible]:outline-solid";
  const chipsClass = "focus-within:outline-solid";
  expect(container.querySelector('[data-slot="input-group"]')).toHaveClass(
    groupClass,
  );
  expect(container.querySelector('[data-slot="combobox-chips"]')).toHaveClass(
    chipsClass,
  );
  const compiler = await compile("@tailwind utilities;");
  const css = compiler.build([
    focusClass,
    groupClass,
    chipsClass,
    "focus-visible:outline-[length:var(--ds-border-width-focused)]",
    "focus-visible:outline-(--ds-border-focused)",
  ]);
  expect(css.match(/(?:^|\n)\s+outline-style: solid;/g)).toHaveLength(3);
  expect(css).toContain("outline-width: var(--ds-border-width-focused)");
  expect(css).toContain("outline-color: var(--ds-border-focused)");
});

test("combobox_clear_and_chip_remove_have_customizable_accessible_names", () => {
  const { rerender } = render(
    <>
      <Combobox items={["木材"]} defaultValue="木材">
        <ComboboxInput aria-label="材料" showClear />
      </Combobox>
      <Combobox multiple defaultValue={["木材"]}>
        <ComboboxChips>
          <ComboboxChip>木材</ComboboxChip>
        </ComboboxChips>
      </Combobox>
    </>,
  );
  expect(
    screen.getByRole("button", { name: "切换选项列表" }),
  ).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "清除选择" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "移除选项" })).toBeInTheDocument();
  rerender(
    <>
      <Combobox items={["木材"]} defaultValue="木材">
        <ComboboxInput
          aria-label="材料"
          showClear
          clearButtonProps={{ "aria-label": "清除材料" }}
        />
      </Combobox>
      <Combobox multiple defaultValue={["木材"]}>
        <ComboboxChips>
          <ComboboxChip removeButtonProps={{ "aria-label": "移除木材" }}>
            木材
          </ComboboxChip>
        </ComboboxChips>
      </Combobox>
    </>,
  );
  expect(screen.getByRole("button", { name: "清除材料" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "移除木材" })).toBeInTheDocument();
});

test("combobox_reduced_motion_compiles_to_no_animation_or_transition", async () => {
  render(
    <Combobox defaultOpen items={[]}>
      <ComboboxInput aria-label="材料" />
      <ComboboxContent>
        <ComboboxEmpty>没有结果</ComboboxEmpty>
        <ComboboxList />
      </ComboboxContent>
    </Combobox>,
  );
  const popup = await screen.findByRole("listbox");
  const content = popup.closest('[data-slot="combobox-content"]');
  const classes = [
    "motion-reduce:data-open:animate-none",
    "motion-reduce:data-closed:animate-none",
    "motion-reduce:transition-none",
  ];
  for (const candidate of classes) expect(content).toHaveClass(candidate);
  const css = (await compile("@tailwind utilities;")).build(classes);
  expect(css).toContain("@media (prefers-reduced-motion: reduce)");
  expect(css.match(/animation: none;/g)).toHaveLength(2);
  expect(css).toContain("transition-property: none;");
});

test("calendar_weekday_and_week_number_use_body_small_token", async () => {
  const { container } = render(
    <Calendar month={new Date(2026, 10, 1)} showWeekNumber />,
  );
  const weekdays = container.querySelectorAll(".rdp-weekday");
  const weekNumbers = container.querySelectorAll(".rdp-week_number");
  expect(weekdays.length).toBe(7);
  expect(weekNumbers.length).toBeGreaterThan(0);
  for (const cell of [...weekdays, ...weekNumbers])
    expect(cell).toHaveClass("[font:var(--ds-font-body-small)]");
  const css = (await compile("@tailwind utilities;")).build([
    "[font:var(--ds-font-body-small)]",
  ]);
  expect(css).toContain("font: var(--ds-font-body-small);");
});
