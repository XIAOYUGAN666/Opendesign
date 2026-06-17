import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import AdminPage from "../features/admin/pages/AdminPage";
import KnowledgeAdminPage from "../features/admin/pages/KnowledgeAdminPage";
import { mockAdminFetch } from "./chat-harness";

describe("Admin UI", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("shows the lightweight admin entry page in Chinese", () => {
    render(<AdminPage />);

    expect(screen.getByRole("heading", { name: "管理员" })).toBeInTheDocument();
    expect(screen.getByText("系统状态")).toBeInTheDocument();
    expect(screen.getByText("智能体服务")).toBeInTheDocument();
    expect(screen.getByText("知识库索引")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "知识库" })).toHaveAttribute("href", "/admin/knowledge");
    expect(screen.queryByText("System health")).toBeNull();
    expect(screen.queryByRole("link", { name: "MCP" })).toBeNull();
  });

  it("loads the rebuilt knowledge workbench", async () => {
    render(<KnowledgeAdminPage />);

    expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
    expect(await screen.findByRole("tab", { name: /文件/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /目录/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /网址/ })).toBeInTheDocument();
    expect(screen.getByText("检索测试")).toBeInTheDocument();
    expect(screen.getByText("配置")).toBeInTheDocument();
    expect(screen.getByText("日志")).toBeInTheDocument();
    expect(await screen.findByText("案例2 柔性光伏支架.pdf")).toBeInTheDocument();
    expect(screen.getByText("解析")).toBeInTheDocument();
    expect(screen.getByText("已完成")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "RFEM MCP" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "工具策略与审计" })).toBeNull();
  });
});
