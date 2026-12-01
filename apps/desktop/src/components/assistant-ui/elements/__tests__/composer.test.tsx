import { render, screen } from "@testing-library/react";
import { ComposerSend } from "@/components/assistant-ui/elements/composer";

describe("ComposerSend visual states", () => {
  test("uses disabled roles for an empty composer and a project-gated draft", () => {
    const { rerender } = render(
      <ComposerSend streaming={false} idle disabled />,
    );
    const send = screen.getByRole("button", { name: "发送消息" });
    expect(send).toBeDisabled();
    expect(send).toHaveClass(
      "size-8",
      "bg-[var(--ds-background-disabled)]",
      "text-[var(--ds-text-disabled)]",
    );

    // The primitive may report a disabled project gate even with a nonempty draft.
    rerender(<ComposerSend streaming={false} idle={false} disabled />);
    expect(send).toBeDisabled();
    expect(send).toHaveClass(
      "disabled:bg-[var(--ds-background-disabled)]",
      "disabled:text-[var(--ds-text-disabled)]",
    );
  });

  test("keeps the active send and stop presentation", () => {
    const { rerender } = render(
      <ComposerSend streaming={false} idle={false} />,
    );
    const send = screen.getByRole("button", { name: "发送消息" });
    expect(send).toBeEnabled();
    expect(send).toHaveClass("bg-foreground", "text-background", "size-8");
    rerender(<ComposerSend streaming idle={false} />);
    expect(screen.getByRole("button", { name: "停止生成" })).toHaveClass(
      "bg-foreground",
      "text-background",
      "size-8",
    );
  });
});
