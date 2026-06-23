import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ComposerToolBar } from "@/tools/ComposerToolBar";

vi.mock("@/tools/ToolRegistryProvider", () => ({
  useToolRegistry: () => ({
    tools: [
      {
        provider: "opendesign-agent-native",
        name: "web_search",
        enabled: false,
      },
    ],
    providers: [],
    isMutating: false,
    setToolEnabled: vi.fn(),
  }),
}));

describe("ComposerToolBar", () => {
  it("does not render a duplicate inert add button", () => {
    render(<ComposerToolBar />);

    expect(screen.queryByRole("button", { name: "添加" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "开启网页搜索工具" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "打开 MCP 工具" })).toBeInTheDocument();
  });
});
