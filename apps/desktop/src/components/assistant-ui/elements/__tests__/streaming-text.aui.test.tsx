import { render, screen } from "@testing-library/react";

import { StreamingTextPart } from "@/components/assistant-ui/elements/streaming-text.aui";

jest.mock("@/components/assistant-ui/elements/markdown-text", () => ({
  MarkdownText: () => <p data-testid="markdown-text">Markdown complete</p>,
}));

describe("StreamingTextPart", () => {
  it("uses StreamingText while running and MarkdownText after completion", () => {
    const view = render(
      <StreamingTextPart
        type="text"
        text="Tokens arrive softly"
        status={{ type: "running" }}
      />,
    );

    const streamingText = view.container.querySelector(
      '[data-slot="streaming-text"]',
    );
    expect(streamingText).toHaveTextContent("Tokens arrive softly");
    expect(streamingText).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByTestId("markdown-text")).not.toBeInTheDocument();

    view.rerender(
      <StreamingTextPart
        type="text"
        text="Tokens arrive softly"
        status={{ type: "complete" }}
      />,
    );

    expect(
      view.container.querySelector('[data-slot="streaming-text"]'),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("markdown-text")).toBeInTheDocument();
  });

  it("handles Chinese CJK text smoothly without breaking word segments or inserting redundant spaces", () => {
    const view = render(
      <StreamingTextPart
        type="text"
        text="你好，OpenDesign 助手！"
        status={{ type: "running" }}
      />,
    );

    const streamingText = view.container.querySelector(
      '[data-slot="streaming-text"]',
    );
    expect(streamingText).toHaveTextContent("你好，OpenDesign 助手！");
    expect(streamingText).toHaveAttribute("aria-busy", "true");
  });

  it("renders null and no lonely blue cursor when text is empty or whitespace during running", () => {
    const view = render(
      <StreamingTextPart
        type="text"
        text=""
        status={{ type: "running" }}
      />,
    );

    expect(view.container.firstChild).toBeNull();

    view.rerender(
      <StreamingTextPart
        type="text"
        text={"   \n\t  "}
        status={{ type: "running" }}
      />,
    );

    expect(view.container.firstChild).toBeNull();
  });
});
