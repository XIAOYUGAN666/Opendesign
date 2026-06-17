import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DataParts } from "../features/chat/assistant-ui/DataParts";

describe("assistant-ui message data fallback", () => {
  it("renders unknown data events without legacy message text parsing", () => {
    render(
      <DataParts
        type="data"
        name="custom_event"
        data={{ status: "ready", value: 42 }}
        status={{ type: "complete" }}
      />,
    );

    expect(screen.getByLabelText("运行数据")).toHaveTextContent("\"value\":42");
  });
});
