import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { McpSnapshotDataPart } from "../features/chat/features/data-parts/mcp-snapshot";
import { SubagentsDataPart } from "../features/chat/features/data-parts/subagents";

describe("Deep Agents assistant-ui data renderers", () => {
  it("renders MCP server state from a data part payload", () => {
    render(<McpSnapshotDataPart data={{ enabled_mcp_servers: ["rfem"] }} />);

    expect(screen.getByLabelText("MCP 状态")).toHaveTextContent("rfem");
  });

  it("renders an empty subagent state without a side panel", () => {
    render(<SubagentsDataPart data={[]} />);

    expect(screen.getByLabelText("子代理状态")).toHaveTextContent("暂无子代理");
    expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
  });
});
