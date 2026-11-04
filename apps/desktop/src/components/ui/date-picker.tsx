"use client";

import * as React from "react";
import { CalendarIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

type SingleCalendarProps = Extract<
  React.ComponentProps<typeof Calendar>,
  { mode: "single" }
>;

/** A controlled date picker composed from the official Popover and Calendar. */
function DatePicker({
  value,
  onValueChange,
  formatDate,
  placeholder,
  disabled,
  calendarProps,
  ...triggerProps
}: Omit<
  React.ComponentProps<typeof Button>,
  "value" | "onChange" | "children"
> & {
  value?: Date;
  onValueChange: (value: Date | undefined) => void;
  formatDate: (value: Date) => string;
  placeholder: React.ReactNode;
  calendarProps?: Omit<SingleCalendarProps, "mode" | "selected" | "onSelect">;
}) {
  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button variant="outline" disabled={disabled} {...triggerProps} />
        }
      >
        <CalendarIcon data-icon="inline-start" />
        {value ? formatDate(value) : placeholder}
      </PopoverTrigger>
      <PopoverContent className="w-auto p-0" align="start">
        <Calendar
          {...calendarProps}
          mode="single"
          selected={value}
          onSelect={onValueChange}
        />
      </PopoverContent>
    </Popover>
  );
}

export { DatePicker };
