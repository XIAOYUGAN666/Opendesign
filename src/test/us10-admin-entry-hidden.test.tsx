import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import AppNav from "../features/chat/components/AppNav";

describe("US10 admin entry hidden", () => {
  it("hides admin and experiment entries for user role", () => {
    render(<AppNav role="user" currentPath="/" />);

    expect(screen.getByText("助手会话")).toBeInTheDocument();
    expect(screen.queryByText("模型配置")).toBeNull();
    expect(screen.queryByText("提示词版本")).toBeNull();
    expect(screen.queryByText("审计日志")).toBeNull();
    expect(screen.queryByText("实验配置")).toBeNull();
  });
});
