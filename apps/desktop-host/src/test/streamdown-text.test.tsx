import { render } from "@testing-library/react";
import { cjk } from "@streamdown/cjk";
import { code } from "@streamdown/code";
import { math } from "@streamdown/math";
import { mermaid } from "@streamdown/mermaid";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { StreamdownText } from "@/components/assistant-ui/streamdown-text";

const streamdown = vi.hoisted(() => ({
  props: [] as unknown[],
}));

vi.mock("@assistant-ui/react-streamdown", () => ({
  StreamdownTextPrimitive: (props: unknown) => {
    streamdown.props.push(props);
    return <div data-testid="streamdown-text" />;
  },
}));

describe("StreamdownText", () => {
  beforeEach(() => {
    streamdown.props = [];
  });

  it("renders without throwing", () => {
    const result = render(<StreamdownText />);
    expect(result.getByTestId("streamdown-text")).toBeTruthy();
  });

  it("uses the mainline Streamdown plugins and safe defaults", () => {
    render(<StreamdownText />);

    expect(streamdown.props).toHaveLength(1);
    expect(streamdown.props[0]).toMatchObject({
      caret: "block",
      plugins: { code, math, mermaid, cjk },
      shikiTheme: ["github-light", "github-dark"],
      linkSafety: { enabled: true },
      security: {
        allowedProtocols: ["https", "http", "mailto"],
        allowDataImages: false,
      },
    });
  });
});
