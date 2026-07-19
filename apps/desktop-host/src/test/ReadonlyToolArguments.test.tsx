import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  ReadonlyToolArguments,
  redactToolArguments,
  shouldCollapseToolArguments,
} from "@/assistant/approval/ReadonlyToolArguments";

describe("ReadonlyToolArguments", () => {
  it("keeps short, non-secret arguments expanded", () => {
    render(<ReadonlyToolArguments args={{ model: "A", case: 1 }} toolName="create_model" />);

    expect(screen.getByText(/"model": "A"/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("collapses every confirmed large-content threshold", () => {
    expect(shouldCollapseToolArguments({ a: 1, b: 2, c: 3, d: 4, e: 5 }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ value: "x".repeat(241) }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ value: "a\n".repeat(8) + "z" }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ value: { text: "x".repeat(801) } }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ value: "x".repeat(1201) }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ code: "short" }, "tool")).toBe(true);
    expect(shouldCollapseToolArguments({ value: "short" }, "run_rfem_script")).toBe(true);
  });

  it("redacts secrets without mutating the original and reveals only the redacted display copy", () => {
    const args = {
      token: "super-secret",
      nested: { authorization: "Bearer secret" },
      content: "visible source",
    };
    const display = redactToolArguments(args);

    expect(display).toEqual({
      token: "[REDACTED]",
      nested: { authorization: "[REDACTED]" },
      content: "visible source",
    });
    expect(args.token).toBe("super-secret");

    render(<ReadonlyToolArguments args={args} toolName="tool" />);
    expect(screen.queryByText(/super-secret/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "显示完整参数" }));
    expect(screen.getByText(/\[REDACTED\]/)).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();
  });
});
