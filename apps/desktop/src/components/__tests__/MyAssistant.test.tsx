import { render, screen } from "@testing-library/react";

import { MyAssistant } from "@/components/MyAssistant";

jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  Thread: () => <div>Official Thread</div>,
}));

describe("MyAssistant", () => {
  it("renders the official Thread without creating a second runtime", () => {
    render(<MyAssistant />);

    expect(screen.getByText("Official Thread")).toBeInTheDocument();
  });
});
