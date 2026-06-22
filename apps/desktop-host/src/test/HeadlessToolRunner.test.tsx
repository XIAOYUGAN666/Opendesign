import { describe, expect, it, vi } from "vitest";
import {
  isHeadlessToolPayload,
  runHeadlessToolPayload,
} from "../tools/headlessTools";

describe("headlessTools", () => {
  it("runs frontend_get_selection from the whitelist", async () => {
    const getSelection = vi
      .spyOn(window, "getSelection")
      .mockReturnValue({ toString: () => "selected text" } as Selection);

    const result = await runHeadlessToolPayload({
      type: "tool",
      tool_call: {
        id: "call_1",
        name: "frontend_get_selection",
        args: {},
      },
    });

    expect(result).toEqual({
      ok: true,
      id: "call_1",
      name: "frontend_get_selection",
      result: "selected text",
    });
    getSelection.mockRestore();
  });

  it("rejects unknown frontend tools", async () => {
    const result = await runHeadlessToolPayload({
      type: "tool",
      tool_call: {
        id: "call_2",
        name: "eval",
        args: {},
      },
    });

    expect(result).toEqual({
      ok: false,
      id: "call_2",
      name: "eval",
      error: "Unknown frontend headless tool: eval",
    });
  });

  it("detects valid payloads", () => {
    expect(
      isHeadlessToolPayload({
        type: "tool",
        tool_call: { id: "call_1", name: "frontend_get_selection", args: {} },
      }),
    ).toBe(true);
    expect(isHeadlessToolPayload({ type: "tool", tool_call: { name: "x" } })).toBe(false);
  });
});
