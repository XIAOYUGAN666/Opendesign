import { createRef, useEffect } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RunStatusPanel } from "@/assistant/runStatus/RunStatusPanel";

describe("RunStatusPanel", () => {
  it("animates width while preserving its mounted subtree", () => {
    const returnFocusRef = createRef<HTMLButtonElement>();
    const mounted = vi.fn();

    function Child() {
      useEffect(() => {
        mounted();
      }, []);
      return <button type="button">内部操作</button>;
    }

    const { rerender } = render(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open returnFocusRef={returnFocusRef}>
          <Child />
        </RunStatusPanel>
      </>,
    );

    const shell = document.querySelector('[data-slot="run-status-panel-shell"]');
    expect(shell).toHaveAttribute("data-state", "open");
    expect(shell).toHaveClass(
      "w-[var(--run-status-panel-width)]",
      "transition-[width]",
      "duration-[220ms]",
      "ease-[cubic-bezier(0.22,1,0.36,1)]",
      "motion-reduce:transition-none",
    );
    expect(screen.getByRole("complementary", { name: "任务状态" })).toHaveClass(
      "overflow-y-auto",
      "w-[var(--run-status-panel-width)]",
    );

    rerender(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open={false} returnFocusRef={returnFocusRef}>
          <Child />
        </RunStatusPanel>
      </>,
    );

    expect(shell).toHaveAttribute("data-state", "closed");
    expect(shell).toHaveAttribute("aria-hidden", "true");
    expect(shell).toHaveAttribute("inert");
    expect(shell).toHaveClass("w-0", "pointer-events-none", "overflow-hidden");
    expect(screen.getByRole("button", { name: "内部操作", hidden: true })).toBeInTheDocument();
    expect(mounted).toHaveBeenCalledOnce();
  });

  it("returns focus to the titlebar toggle when closing from inside", async () => {
    const returnFocusRef = createRef<HTMLButtonElement>();
    const { rerender } = render(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open returnFocusRef={returnFocusRef}>
          <button type="button">内部操作</button>
        </RunStatusPanel>
      </>,
    );

    screen.getByRole("button", { name: "内部操作" }).focus();
    rerender(
      <>
        <button ref={returnFocusRef} type="button">状态栏开关</button>
        <RunStatusPanel open={false} returnFocusRef={returnFocusRef}>
          <button type="button">内部操作</button>
        </RunStatusPanel>
      </>,
    );

    await waitFor(() => expect(returnFocusRef.current).toHaveFocus());
  });
});
