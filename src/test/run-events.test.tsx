import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DataParts } from "../features/chat/assistant-ui/DataParts";

describe("assistant-ui run data parts", () => {
  it("renders MCP run snapshots as message-local data", () => {
    render(
      <DataParts
        type="data"
        name="mcp_snapshot"
        data={{ enabled_mcp_servers: ["rfem"], enabled_tool_groups: ["rfem.read"] }}
        status={{ type: "complete" }}
      />,
    );

    const snapshot = screen.getByLabelText("MCP 状态");
    expect(within(snapshot).getByText("rfem")).toBeInTheDocument();
    expect(screen.queryByLabelText("Run inspector")).not.toBeInTheDocument();
  });

  it("renders subagent state as message-local data", () => {
    render(
      <DataParts
        type="data"
        name="subagents"
        data={[
          { name: "knowledge-researcher", status: "started" },
          { name: "rfem-engineer", status: "completed" },
        ]}
        status={{ type: "complete" }}
      />,
    );

    const subagents = screen.getByLabelText("子代理状态");
    expect(within(subagents).getByText(/knowledge-researcher/)).toBeInTheDocument();
    expect(within(subagents).getByText(/rfem-engineer/)).toBeInTheDocument();
  });
});
