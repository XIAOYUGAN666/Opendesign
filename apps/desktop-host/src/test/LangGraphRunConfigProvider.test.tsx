import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  LangGraphRunConfigProvider,
  useLangGraphResumeRunConfig,
} from "@/assistant/interrupts/LangGraphRunConfigProvider";

const mocks = vi.hoisted(() => ({
  onRunStart: undefined as (() => void) | undefined,
  state: {
    composer: {
      runConfig: {
        custom: {
          model: "deepseek:deepseek-v4-flash",
          approval_mode: "auto",
        },
      },
    },
    threads: { mainThreadId: "thread-1" },
  },
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mocks.state) => unknown) =>
    selector(mocks.state),
  useAuiEvent: (event: string, callback: () => void) => {
    if (event === "thread.runStart") mocks.onRunStart = callback;
  },
}));

function SnapshotProbe() {
  const snapshot = useLangGraphResumeRunConfig(mocks.state.composer.runConfig) as {
    custom?: { approval_mode?: string };
  };
  return <output aria-label="恢复审批模式">{snapshot.custom?.approval_mode}</output>;
}

describe("LangGraphRunConfigProvider", () => {
  it("uses the approval mode captured for the interrupted run", () => {
    const view = render(
      <LangGraphRunConfigProvider>
        <SnapshotProbe />
      </LangGraphRunConfigProvider>,
    );

    act(() => {
      mocks.onRunStart?.();
    });
    mocks.state.composer.runConfig = {
      custom: {
        model: "deepseek:deepseek-v4-flash",
        approval_mode: "skip",
      },
    };
    view.rerender(
      <LangGraphRunConfigProvider>
        <SnapshotProbe />
      </LangGraphRunConfigProvider>,
    );

    expect(screen.getByLabelText("恢复审批模式")).toHaveTextContent("auto");
  });
});
