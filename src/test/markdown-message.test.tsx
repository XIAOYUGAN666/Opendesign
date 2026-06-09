import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import MarkdownMessage from "../features/chat/components/MarkdownMessage";

describe("MarkdownMessage", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("renders GFM tables", () => {
    render(<MarkdownMessage content={"| Name | Value |\n| --- | --- |\n| Alpha | 1 |"} />);

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Name" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Alpha" })).toBeInTheDocument();
  });

  it("renders single line breaks as br elements", () => {
    const { container } = render(<MarkdownMessage content={"first line\nsecond line"} />);

    expect(container.querySelector("br")).toBeInTheDocument();
    expect(screen.getByText(/first line/)).toHaveTextContent("first line");
    expect(screen.getByText(/second line/)).toHaveTextContent("second line");
  });

  it("does not render raw HTML nodes", () => {
    render(<MarkdownMessage content={'<span data-testid="raw-html">unsafe</span>'} />);

    expect(screen.queryByTestId("raw-html")).not.toBeInTheDocument();
  });

  it("does not expose javascript links as clickable hrefs", () => {
    const { container } = render(<MarkdownMessage content={"[unsafe](javascript:alert(1))"} />);

    const link = container.querySelector("a");
    expect(link?.getAttribute("href") ?? "").not.toMatch(/^javascript:/i);
  });

  it("batches very long markdown rendering through requestAnimationFrame", () => {
    const callbacks: FrameRequestCallback[] = [];
    const requestAnimationFrameMock = vi.fn((callback: FrameRequestCallback) => {
      callbacks.push(callback);
      return callbacks.length;
    });
    const cancelAnimationFrameMock = vi.fn();
    vi.stubGlobal("requestAnimationFrame", requestAnimationFrameMock);
    vi.stubGlobal("cancelAnimationFrame", cancelAnimationFrameMock);

    render(<MarkdownMessage content={`final ${"x".repeat(50_001)}`} />);

    expect(requestAnimationFrameMock).toHaveBeenCalledTimes(1);

    act(() => {
      callbacks.forEach((callback) => callback(0));
    });

    expect(screen.getByText(/final/)).toBeInTheDocument();
  });
});
