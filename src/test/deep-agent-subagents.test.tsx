import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SubagentActivityPanel } from "../features/chat/components/SubagentActivityPanel";

describe("SubagentActivityPanel", () => {
  it("renders Deep Agents subagent cards", () => {
    render(
      <SubagentActivityPanel
        subagents={[
          { id: "call-1", name: "knowledge-researcher", status: "started" },
          { id: "call-2", name: "rfem-engineer", status: "completed" },
        ]}
      />,
    );

    expect(screen.getByText("knowledge-researcher")).toBeInTheDocument();
    expect(screen.getByText("rfem-engineer")).toBeInTheDocument();
    expect(screen.getByText("运行中")).toBeInTheDocument();
    expect(screen.getByText("已完成")).toBeInTheDocument();
  });
});
