import { render, screen } from "@testing-library/react";

import { MyAssistant } from "@/features/chat/MyAssistant";

const runtime = { id: "runtime" };
const useStreamRuntime = jest.fn((options: unknown) => {
  void options;
  return runtime;
});

jest.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (options: unknown) => useStreamRuntime(options),
}));

jest.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({
    children,
    runtime: providedRuntime,
  }: React.PropsWithChildren<{ runtime: unknown }>) => (
    <div data-runtime={providedRuntime === runtime ? "expected" : "wrong"}>
      {children}
    </div>
  ),
}));

jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  Thread: () => <div>Official Thread</div>,
}));

describe("MyAssistant", () => {
  it("forwards only apiUrl and assistantId to the official LangChain runtime", () => {
    render(<MyAssistant apiUrl="http://127.0.0.1:8123" assistantId="agent" />);

    expect(useStreamRuntime).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:8123",
      assistantId: "agent",
    });
    expect(screen.getByText("Official Thread").parentElement).toHaveAttribute(
      "data-runtime",
      "expected",
    );
  });
});
