import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandItem,
  CommandList,
} from "@/components/ui/command";

describe("Command Primitive", () => {
  test("renders group items correctly", () => {
    render(
      <Command>
        <CommandList>
          <CommandEmpty>No results found</CommandEmpty>
          <CommandGroup heading="Models">
            <CommandItem>DeepSeek Flash</CommandItem>
            <CommandItem>GPT-5.6 Luna</CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>,
    );

    expect(screen.getByText("Models")).toBeInTheDocument();
    expect(screen.getByText("DeepSeek Flash")).toBeInTheDocument();
    expect(screen.getByText("GPT-5.6 Luna")).toBeInTheDocument();
  });
});
