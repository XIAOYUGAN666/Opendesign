import { render, screen } from "@testing-library/react";
import { createElement } from "react";
import { describe, expect, it } from "vitest";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { buttonVariants } from "@/components/ui/button";

describe("buttonVariants", () => {
  it("uses a short color-only transition without moving shared buttons", () => {
    const classes = buttonVariants();

    expect(classes).toContain("transition-colors");
    expect(classes).toContain("duration-150");
    expect(classes).toContain("ease-out");
    expect(classes).toContain("motion-reduce:transition-none");
    expect(classes).not.toContain("transition-all");
    expect(classes).not.toContain("translate-y-px");
  });

  it("preserves semantic hover colors for shared button variants", () => {
    expect(buttonVariants({ variant: "ghost" })).toContain("hover:bg-muted");
    expect(buttonVariants({ variant: "outline" })).toContain("hover:bg-muted");
    expect(buttonVariants({ variant: "default" })).toContain("hover:bg-primary/80");
    expect(buttonVariants({ variant: "destructive" })).toContain(
      "hover:bg-destructive/20",
    );
  });

  it("does not scale tooltip icon buttons while pressed", () => {
    render(
      createElement(
        TooltipIconButton,
        { "aria-label": "测试按钮", tooltip: "测试按钮" },
        "测试",
      ),
    );

    expect(screen.getByRole("button", { name: "测试按钮" })).not.toHaveClass(
      "active:scale-90",
    );
  });
});
