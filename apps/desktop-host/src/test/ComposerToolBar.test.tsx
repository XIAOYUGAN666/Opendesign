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

vi.mock("@/capabilities/CapabilityManagerProvider", () => ({
  useCapabilityManager: () => ({
    capabilities: [],
    enabledCount: 0,
    isMutating: false,
    setCapabilityEnabled: vi.fn(),
  }),
}));

describe("ComposerToolBar", () => {
  it("renders search and capability manager entries", () => {
    render(<ComposerToolBar />);

    expect(screen.queryByRole("button", { name: "添加" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "开启网页搜索工具" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "打开能力管理" })).toBeInTheDocument();
  });
});
