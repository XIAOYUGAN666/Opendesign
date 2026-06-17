import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TodosDataPart } from "../features/chat/features/data-parts/todos";

describe("assistant-ui chat state data parts", () => {
  it("renders todo state from Deep Agents as message-local data", () => {
    render(
      <TodosDataPart
        data={[
          { content: "Read plan", status: "completed" },
          { content: "Implement refactor", status: "in_progress" },
        ]}
      />,
    );

    expect(screen.getByLabelText("任务计划")).toHaveTextContent("Read plan completed");
    expect(screen.getByLabelText("任务计划")).toHaveTextContent("Implement refactor in_progress");
  });
});
