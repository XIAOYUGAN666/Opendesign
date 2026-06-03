import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  jsonResponse,
  mockAdminFetch,
  readyKnowledgeStatus,
} from "./chat-harness";

import AdminPage from "../features/admin/pages/AdminPage";
import KnowledgeAdminPage from "../features/admin/pages/KnowledgeAdminPage";
import McpAdminPage from "../features/admin/pages/McpAdminPage";

describe("Admin UI", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("shows the lightweight admin entry page", () => {
    render(<AdminPage />);

    expect(screen.getByRole("heading", { name: "管理员" })).toBeInTheDocument();
    expect(screen.getByText("System health")).toBeInTheDocument();
    expect(screen.getByText("Agent Server")).toBeInTheDocument();
    expect(screen.getByText("Knowledge Index")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "知识库" })).toHaveAttribute("href", "/admin/knowledge");
    expect(screen.getByRole("link", { name: "MCP" })).toHaveAttribute("href", "/admin/mcp");
  });

  it("loads only knowledge and indexing areas on the knowledge page", async () => {
    render(<KnowledgeAdminPage />);

    expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "知识来源" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "索引任务" })).toBeInTheDocument();
    expect(screen.getByText("Chunks")).toBeInTheDocument();
    expect(screen.getByText("Updated")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "RFEM MCP" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "工具策略与审计" })).toBeNull();

    expect(await screen.findByText("RFEM6用户手册")).toBeInTheDocument();
    expect(screen.getByText("Dlubal公众号文章 #1")).toBeInTheDocument();
    expect(screen.getByText("rebuild-0")).toBeInTheDocument();
  });

  it("shows global knowledge status on the admin knowledge page", async () => {
    render(<KnowledgeAdminPage />);

    expect(await screen.findByText("索引状态")).toBeInTheDocument();
    expect(screen.getByText("ready / 12 chunks")).toBeInTheDocument();
  });

  it("keeps sources and jobs visible when global knowledge status fails", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
        throw new Error("status unavailable");
      }

      if (url.endsWith("/api/admin/knowledge/sources")) {
        return jsonResponse({
          items: [
            {
              id: "pdf-1",
              type: "pdf",
              title: "RFEM6用户手册",
              category: "软件使用手册",
              path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
              enabled: true,
              status: "discovered",
            },
          ],
        });
      }

      if (url.endsWith("/api/admin/knowledge/index-jobs")) {
        return jsonResponse({
          items: [
            {
              id: "rebuild-0",
              mode: "rebuild",
              status: "completed",
              progress: 1,
              started_at: "2026-05-26T12:00:00Z",
              finished_at: "2026-05-26T12:03:00Z",
            },
          ],
        });
      }

      throw new Error(`Unexpected request: ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<KnowledgeAdminPage />);

    expect(await screen.findByText("RFEM6用户手册")).toBeInTheDocument();
    expect(screen.getByText("rebuild-0")).toBeInTheDocument();
    expect(screen.getByText("未知")).toBeInTheDocument();
    expect(screen.getByText("索引状态暂时不可用")).toBeInTheDocument();
  });

  it("loads only RFEM MCP, policies, and audit areas on the MCP page", async () => {
    render(<McpAdminPage />);

    expect(screen.getByRole("heading", { name: "MCP" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "RFEM MCP" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "工具策略与审计" })).toBeInTheDocument();
    expect(screen.getByText("Risk policy")).toBeInTheDocument();
    expect(screen.getByText("Audit trail")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "知识来源" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "索引任务" })).toBeNull();

    expect(await screen.findByText("http://127.0.0.1:8000/mcp")).toBeInTheDocument();
    expect(screen.getByText("rfem_create_member_load")).toBeInTheDocument();
    expect(screen.getByText("暂无审计记录")).toBeInTheDocument();
  });

  it("triggers source scan and index rebuild actions", async () => {
    const fetchMock = mockAdminFetch([
      readyKnowledgeStatus,
      readyKnowledgeStatus,
      { ...readyKnowledgeStatus, status: "indexing", latest_job: { id: "rebuild-1", status: "queued", progress: 0 } },
    ]);
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("button", { name: "扫描来源" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/scan",
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByText("D:\\AI\\Dlubal\\知识库合集")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "重建索引" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/index/rebuild",
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByText("rebuild-1")).toBeInTheDocument();
    expect(screen.getByText("indexing / 12 chunks")).toBeInTheDocument();
  });

  it("imports admin-provided knowledge sources", async () => {
    const fetchMock = mockAdminFetch();
    render(<KnowledgeAdminPage />);

    fireEvent.change(await screen.findByLabelText("资料来源"), {
      target: {
        value: "D:\\projects\\用户提供-RFEM案例.pdf\nhttps://docs.dlubal.com/project-note",
      },
    });
    fireEvent.change(screen.getByLabelText("分类"), {
      target: { value: "项目资料" },
    });
    fireEvent.click(screen.getByRole("button", { name: "添加来源" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/import",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            sources: ["D:\\projects\\用户提供-RFEM案例.pdf", "https://docs.dlubal.com/project-note"],
            category: "项目资料",
          }),
        }),
      );
    });
    expect(await screen.findByText("用户提供-RFEM案例")).toBeInTheDocument();
    expect(screen.getByText("docs.dlubal.com/project-note")).toBeInTheDocument();
  });
});



