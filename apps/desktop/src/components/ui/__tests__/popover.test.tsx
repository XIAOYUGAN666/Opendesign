import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

describe("Popover Primitive", () => {
  test("renders trigger and opens content on click", async () => {
    const user = userEvent.setup();

    render(
      <Popover>
        <PopoverTrigger>Open Popover</PopoverTrigger>
        <PopoverContent>Popover Body Content</PopoverContent>
      </Popover>,
    );

    const trigger = screen.getByRole("button", { name: "Open Popover" });
    expect(trigger).toBeInTheDocument();

    await user.click(trigger);

    expect(screen.getByText("Popover Body Content")).toBeInTheDocument();
  });
});
