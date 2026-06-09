import { describe, expect, it } from "vitest";

import { findToolRenderer, renderToolWithRegistry } from "../features/chat/tools/registry";
import type { ToolCallSnapshot } from "../features/chat/lib/toolCalls";

const snapshot: ToolCallSnapshot = {
  callId: "call-1",
  name: "mcp__mock__search_catalog",
  input: { query: "beam" },
  output: { status: "ok" },
  status: "finished",
};

describe("tool renderer registry", () => {
  it("matches renderer_key before canonical name and fallback", () => {
    const renderer = findToolRenderer({
      snapshot,
      descriptor: {
        type: "tool",
        connector_id: "mock",
        name: "search_catalog",
        canonical_name: "mcp__mock__search_catalog",
        display: { renderer_key: "mock.search_catalog" },
      },
    });

    expect(renderer.id).toBe("generic-mcp");
  });

  it("falls back to generic mcp renderer for unknown mcp tools", () => {
    const renderer = findToolRenderer({
      snapshot: { ...snapshot, name: "mcp__future__unknown_tool" },
    });

    expect(renderer.id).toBe("generic-mcp");
  });

  it("does not render registry cards for non-mcp tools", () => {
    expect(
      renderToolWithRegistry({
        snapshot: { ...snapshot, name: "custom_business_tool" },
      }),
    ).toBeNull();
  });
});
