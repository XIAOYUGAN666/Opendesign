import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import AppNav from "../features/chat/components/AppNav";

afterEach(() => {
  cleanup();
});

describe("US10 admin entry hidden", () => {
  it("hides the admin shell entry for user role", () => {
    render(<AppNav role="user" currentPath="/" />);

    expect(screen.getByText("助手会话")).toBeInTheDocument();
    expect(screen.queryByText("管理员")).toBeNull();
    expect(screen.queryByText("模型配置")).toBeNull();
    expect(screen.queryByText("提示词版本")).toBeNull();
    expect(screen.queryByText("审计日志")).toBeNull();
    expect(screen.queryByText("实验配置")).toBeNull();
  });

  it("shows only the reserved admin shell entry for admin role", () => {
    render(<AppNav role="admin" currentPath="/admin" />);

    expect(screen.getByText("助手会话")).toBeInTheDocument();
    expect(screen.getByText("管理员")).toBeInTheDocument();
    expect(screen.getByText("知识库")).toBeInTheDocument();
    expect(screen.getByText("MCP")).toBeInTheDocument();
    expect(screen.queryByText("模型配置")).toBeNull();
    expect(screen.queryByText("提示词版本")).toBeNull();
    expect(screen.queryByText("审计日志")).toBeNull();
  });

  it("hides knowledge and MCP admin pages for user role", () => {
    render(<AppNav role="user" currentPath="/" />);

    expect(screen.queryByText("知识库")).toBeNull();
    expect(screen.queryByText("MCP")).toBeNull();
  });
});
