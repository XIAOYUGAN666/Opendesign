import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { StreamdownText } from "./streamdown-text";

vi.mock("@assistant-ui/react-streamdown", () => ({
  StreamdownTextPrimitive: () => <div data-testid="streamdown-text" />,
}));

describe("StreamdownText", () => {
  it("renders without throwing", () => {
    const result = render(<StreamdownText />);
    expect(result.getByTestId("streamdown-text")).toBeTruthy();
  });
});
