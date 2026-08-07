import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";

import { BottomDockLayout } from "@/components/layouts/bottom-dock-layout";

describe("BottomDockLayout", () => {
  test("provides a bottom dock slot without importing a feature", () => {
    render(
      <BottomDockLayout>
        <form aria-label="发送消息" />
      </BottomDockLayout>,
    );

    expect(screen.getByRole("form", { name: "发送消息" })).toBeInTheDocument();
  });
});
