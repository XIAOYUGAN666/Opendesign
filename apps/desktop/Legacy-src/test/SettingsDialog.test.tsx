import { useRef, useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FontProvider } from "@/fonts/FontProvider";
import { SettingsDialog } from "@/settings/SettingsDialog";
import { ThemeProvider } from "@/theme/ThemeProvider";

vi.mock("@/settings/ArchivedThreadsView", () => ({
  ArchivedThreadsView: () => <p>归档内容</p>,
}));

function Harness() {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  return (
    <ThemeProvider>
      <FontProvider>
        <button ref={triggerRef} type="button" onClick={() => setOpen(true)}>
          设置
        </button>
        <SettingsDialog
          open={open}
          onOpenChange={setOpen}
          returnFocusRef={triggerRef}
        />
      </FontProvider>
    </ThemeProvider>
  );
}

describe("SettingsDialog", () => {
  it("renders the approved two-column settings scope", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));

    expect(screen.getByRole("dialog", { name: "设置" })).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "设置导航" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "外观" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("button", { name: "已归档任务" })).toBeInTheDocument();
    expect(screen.getByRole("radiogroup", { name: "主题" })).toBeInTheDocument();
    expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
  });

  it("switches to archived tasks without leaving the settings dialog", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));
    await user.click(screen.getByRole("button", { name: "已归档任务" }));

    expect(screen.getByRole("button", { name: "已归档任务" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByText("归档内容")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "设置" })).toBeInTheDocument();
  });

  it("closes with the close button and returns focus", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "设置" });

    await user.click(trigger);
    await user.click(screen.getByRole("button", { name: "关闭设置" }));

    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("closes with Escape", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));
    await user.keyboard("{Escape}");

    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
  });

  it("closes when the backdrop is clicked", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));
    const backdrop = document.querySelector<HTMLElement>(
      '[data-slot="dialog-overlay"]',
    );
    expect(backdrop).not.toBeNull();
    await user.click(backdrop!);

    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
  });
});
