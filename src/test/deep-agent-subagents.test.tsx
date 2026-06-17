import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SubagentsDataPart } from "../features/chat/features/data-parts/subagents";

describe("SubagentsDataPart", () => {
  it("renders Deep Agents subagent cards as assistant-ui data", () => {
    render(
      <SubagentsDataPart
        data={[
          { id: "call-1", name: "knowledge-researcher", status: "started" },
          { id: "call-2", name: "rfem-engineer", status: "completed" },
        ]}
      />,
    );

    const panel = screen.getByLabelText("子代理状态");
    expect(within(panel).getByText(/knowledge-researcher/)).toBeInTheDocument();
    expect(within(panel).getByText(/rfem-engineer/)).toBeInTheDocument();
  });
});
