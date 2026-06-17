import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DataParts } from "../features/chat/assistant-ui/DataParts";

describe("assistant-ui task data part", () => {
  it("renders Deep Agents todos as message-local data instead of a right Agent State panel", () => {
    render(
      <DataParts
        type="data"
        name="todos"
        data={[
          { content: "Read RFEM docs", status: "completed" },
          { content: "Create model", status: "in_progress" },
        ]}
        status={{ type: "complete" }}
      />,
    );

    const plan = screen.getByLabelText("任务计划");
    expect(within(plan).getByText(/Read RFEM docs/)).toBeInTheDocument();
    expect(within(plan).getByText(/Create model/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
  });
});
